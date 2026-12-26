"""
ResHub LangGraph Backend — agents/graph.py
==========================================
LangGraph workflow for ResHub Agent.
"""

import json
import logging
from functools import lru_cache
from typing import Optional
from typing_extensions import TypedDict
from app.core.settings import MODEL
from app.integrations.providers import AssistantProviders
from app.rag.grounding import answer_question
from app.services.history import memory as retrieve_memory
from app.services.resource import project_headers, project_evidence
from langgraph.graph import END, START, StateGraph

# Import sub-modules
from app.agents.classifier import classify_and_route
from app.services.action import create_batch
from app.agents.item_tools import item_tool
from app.agents.folder_tools import FOLDER_TOOLS, folder_tool
from app.services.folder import FolderService






# ─── STATE SCHEMA ─────────────────────────────────────────────

class AgentState(TypedDict):
    providers: AssistantProviders
    # identifiers
    user_id: int
    user_unique_id: str
    username:     str
    folder_id:    Optional[int]
    # DB handle
    db:           object
    # conversation
    messages:     list[dict]   # active turn history [{role, content}]
    user_message: str          # latest user prompt
    # routing
    intent:       str          # greeting|tool_call|rag|search|pending
    pending_tool: Optional[str]
    pending_arg:  Optional[str]
    tool_args:    dict
    # context
    rag_context:  str          # document chunks
    memory_context: str        # scoped conversation summary
    context_docs: list
    # output
    final_answer: str
    agent_result: Optional[dict]

# ─── TOOL EXECUTOR NODE ─────────────────────────────────────────

def execute_tool(state: AgentState) -> AgentState:
    tool   = state["pending_tool"]
    args   = state["tool_args"]
    result = _dispatch(tool, args, state)

    tool_msg = {"role": "tool", "content": json.dumps(result), "name": tool}
    return {
        **state,
        "messages":     state["messages"] + [tool_msg],
        "final_answer": result.get("message", str(result)),
        "agent_result": result,
        "intent":       result.get("intent", state["intent"]),
        # clear pending state after execution
        "pending_tool": None,
        "pending_arg":  None,
    }


def _dispatch(tool: str, args: dict, state: AgentState) -> dict:
    db        = state.get("db")
    folder_id = state.get("folder_id")

    user_id = state["user_id"]
    if tool == "create_batch":
        return create_batch(db, user_id, folder_id, args)
    if tool in FOLDER_TOOLS:
        return folder_tool(tool, args["folder_name"], FolderService(db, user_id))
    if tool in {"create_todo", "delete_todo", "create_note", "delete_note"}:
        return item_tool(tool, args, db, folder_id, user_id)
    if tool == "list_resources":
        return _list_resources(db, folder_id, user_id)
    if tool == "generate_summary":
        return _generate_summary(db, folder_id, state)
    return {"status": "error", "message": f"Unknown tool: {tool}"}


def _list_resources(db, folder_id: Optional[int], user_id: int) -> dict:
    if folder_id is None:
        return {"status": "error", "message": "⚠️ Open a project folder to see its resources."}
    resources = project_headers(db, user_id, folder_id)
    if not resources:
        return {"status": "success", "message": "No resources uploaded yet. Upload files from the Resources tab."}
    indexed = sum(bool(row.indexed) for row in resources)
    lines = [f"Files in this project: {len(resources)} · Indexed: {indexed}"]
    for row in resources:
        name = " ".join(row.filename.splitlines())
        status = "Indexed" if row.indexed else "Not indexed"
        lines.append(f"• {name} — {status}")
    return {"status": "success", "message": "\n".join(lines)}


def _generate_summary(db, folder_id: Optional[int], state: AgentState) -> dict:
    if folder_id is None:
        return {"status": "error", "message": "⚠️ Open a project folder to generate a summary."}

    providers = state["providers"]
    from app.services.summary import generate_summary
    return generate_summary(db, state["user_id"], folder_id, providers.collection, providers.complete, MODEL,
                            mode=state["tool_args"].get("mode", "detailed"))


# ─── WEB SEARCH FALLBACK NODE ───────────────────────────────────

def web_search_node(state: AgentState) -> AgentState:
    query = state["user_message"]
    try:
        results = state["providers"].search(query)
    except Exception as exc:
        logging.error("web_search_failed error=%s", type(exc).__name__)
        results = ["Web search unavailable. Please retry later."]

    synthesis = "\n\n".join(results) if results else "No results found."
    return {**state, "intent": "search", "final_answer": "Web results\n\n" + synthesis}


# ─── FINALISE NODE ──────────────────────────────────────────────

def finalise(state: AgentState) -> AgentState:
    assistant_msg = {"role": "assistant", "content": state["final_answer"]}
    updated = state["messages"] + [assistant_msg]
    return {**state, "messages": updated}


# ─── CONDITIONAL EDGES ──────────────────────────────────────────

def route_after_classify(state: AgentState) -> str:
    intent = state["intent"]
    if intent == "tool_call":
        return "execute_tool"
    if intent == "search":
        return "web_search_node"
    return "finalise"  # greeting | rag | pending


# ─── GRAPH COMPILATION ──────────────────────────────────────────

@lru_cache(maxsize=1)
def build_graph():
    g = StateGraph(AgentState)

    g.add_node("classify_and_route", classify_and_route)
    g.add_node("execute_tool",       execute_tool)
    g.add_node("web_search_node",    web_search_node)
    g.add_node("finalise",           finalise)

    g.add_edge(START, "classify_and_route")

    g.add_conditional_edges(
        "classify_and_route",
        route_after_classify,
        {
            "execute_tool":    "execute_tool",
            "web_search_node": "web_search_node",
            "finalise":        "finalise",
        },
    )

    g.add_edge("execute_tool",    "finalise")
    g.add_edge("web_search_node", "finalise")
    g.add_edge("finalise",        END)

    return g.compile()


agent_graph = build_graph()


# ─── PUBLIC ENTRY POINT ─────────────────────────────────────────

def run_graph(
    user_message:   str,
    user_unique_id: str,
    username:       str,
    db:             object,
    user_id:        int,
    session_id:     str,
    folder_id:      Optional[int] = None,
    rag_context:    str           = "",
    providers: AssistantProviders | None = None,
) -> dict:
    """ 
    Main entry point for the chat router, integrated with user memory.
    """
    providers = providers or AssistantProviders()

    from app.services.history import context_messages
    buffer = context_messages(db, user_id, folder_id, session_id)

    memory_context = ""

    history = list(buffer)
    history.append({"role": "user", "content": user_message})

    initial: AgentState = {
        "providers": providers,
        "user_id": user_id,
        "user_unique_id": user_unique_id,
        "username":       username,
        "folder_id":      folder_id,
        "db":             db,
        "messages":       history,
        "user_message":   user_message,
        "intent":         "",
        "pending_tool":   None,
        "pending_arg":    None,
        "tool_args":      {},
        "rag_context":    rag_context,
        "memory_context": memory_context,
        "context_docs":   [],
        "final_answer":   "",
        "agent_result":   None,
    }

    try:
        final = agent_graph.invoke(initial)
        intent = final["intent"]
    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg:
            err_text = "⚠️ Groq API rate limit reached. Please wait a moment before trying again."
        else:
            logging.error("Agent request failed (%s)", type(e).__name__)
            err_text = "Unable to process this request. Please retry."
        
        async def err_stream():
            yield err_text
        
        return {
            "stream": err_stream(),
            "final_answer": err_text,
            "intent": "error",
            "agent_result": None
        }

    if intent == "rag":
        if folder_id is None:
            final["final_answer"] = "Open a project folder to ask about its files."
        else:
            docs = project_evidence(db, user_id, folder_id, user_message, providers.retrieve)
            if docs:
                memory_context = retrieve_memory(db, user_id, folder_id, session_id)
            final["final_answer"], final["context_docs"] = answer_question(
                providers.complete, history, memory_context, docs)
    elif intent == "general":
        memory_context = retrieve_memory(db, user_id, folder_id, session_id)

    async def stream_generator():
        if intent == "general" and not final.get("agent_result"):
            from app.agents.prompts import CHAT_SYSTEM_PROMPT_TEMPLATE
            build = [{"role": "system", "content": CHAT_SYSTEM_PROMPT_TEMPLATE.format(USER_ID=username)}]
            if memory_context or rag_context:
                build.append({"role": "user", "content": json.dumps({
                    "memory": memory_context, "project_excerpts": rag_context,
                })})
            build.extend(history)

            async for token in providers.stream(build):
                yield token
        else:
            # Pre-generated answer from tool or search
            yield final["final_answer"]

    return {
        "distill": providers.complete,
        "stream":       stream_generator(),
        "final_answer": final["final_answer"], # fallback
        "intent":       intent,
        "context_docs": final.get("context_docs", []),
        "agent_result": final.get("agent_result"),
    }
