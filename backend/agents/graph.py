"""
ResHub LangGraph Backend — agents/graph.py
==========================================
LangGraph workflow for ResHub Agent.
"""

import json
import os
import logging
from functools import lru_cache
from typing import Optional
from typing_extensions import TypedDict
from dotenv import load_dotenv
from duckduckgo_search import DDGS
from groq import Groq
from langgraph.graph import END, START, StateGraph

# Import sub-modules
from agents.classifier import classify_and_route
from agents.memory import UserMemory
from item_service import ItemService
from transactions import transaction
from agents.folder_tools import FOLDER_TOOLS, folder_tool
from folder_service import FolderService

load_dotenv()

# Groq Client & Model Config
_groq = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "openai/gpt-oss-20b"

# ─── STATE SCHEMA ─────────────────────────────────────────────

class AgentState(TypedDict):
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
    memory_context: str        # soul chunks retrieved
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
    if tool in FOLDER_TOOLS:
        return folder_tool(tool, args["folder_name"], FolderService(db, user_id))
    if tool == "create_todo":
        return _create_todo(args, db, folder_id)
    if tool == "delete_todo":
        return _delete_todo(args, db, folder_id, user_id)
    if tool == "create_note":
        return _create_note(args, db, folder_id)
    if tool == "delete_note":
        return _delete_note(args, db, folder_id, user_id)
    if tool == "list_resources":
        return _list_resources(db, folder_id, user_id)
    if tool == "generate_summary":
        return _generate_summary(db, folder_id, state)
    return {"status": "error", "message": f"Unknown tool: {tool}"}


# ── Real handlers wired to existing SQLAlchemy models ────────────────────────

def _create_todo(args: dict, db, folder_id: Optional[int]) -> dict:
    if folder_id is None:
        return {"status": "error", "message": "⚠️ Open a project folder first, then I can add tasks."}
    from database import Task
    text = args["todo_name"].strip()
    with transaction(db):
        ItemService(db, folder_id, Task).create(text=text)
    return {"status": "success", "message": f"✅ Task added: **{text}**", "intent": "task_agent"}


def _delete_todo(args: dict, db, folder_id: Optional[int], user_id: int) -> dict:
    if folder_id is None:
        return {"status": "error", "message": "⚠️ Open a project folder first."}
    from database import Task
    
    name  = args["todo_name"].strip()
    service = ItemService(db, folder_id, Task)
    matches = service.named_matches(name)
    if not matches:
        return {"status": "not_found", "message": "No matching task found."}
    if len(matches) > 1:
        return {"status": "ambiguous", "message": "Multiple tasks match. Please specify a unique name or select one in the workspace."}
    match = matches[0]
    label = match.text
    with transaction(db):
        service.delete(match, user_id)
    return {"status": "success", "message": f"🗑️ Task **{label}** deleted.", "intent": "task_agent"}


def _create_note(args: dict, db, folder_id: Optional[int]) -> dict:
    if folder_id is None:
        return {"status": "error", "message": "⚠️ Open a project folder first, then I can add notes."}
    from database import Note
    title = args["note_title"].strip()
    with transaction(db):
        ItemService(db, folder_id, Note).create(title=title, content="")
    return {"status": "success", "message": f"✅ Note created: **{title}**", "intent": "notes_agent"}


def _delete_note(args: dict, db, folder_id: Optional[int], user_id: int) -> dict:
    if folder_id is None:
        return {"status": "error", "message": "⚠️ Open a project folder first."}
    from database import Note
    
    title = args["note_title"].strip()
    service = ItemService(db, folder_id, Note)
    matches = service.named_matches(title)
    if not matches:
        return {"status": "not_found", "message": "No matching note found."}
    if len(matches) > 1:
        return {"status": "ambiguous", "message": "Multiple notes match. Please specify a unique name or select one in the workspace."}
    match = matches[0]
    label = match.title
    with transaction(db):
        service.delete(match, user_id)
    return {"status": "success", "message": f"🗑️ Note **{label}** deleted.", "intent": "notes_agent"}


def _list_resources(db, folder_id: Optional[int], user_id: int) -> dict:
    if folder_id is None:
        return {"status": "error", "message": "⚠️ Open a project folder to see its resources."}
    from folder_repository import resource_headers
    resources = resource_headers(db, folder_id, user_id)
    if not resources:
        return {"status": "success", "message": "No resources uploaded yet. Upload files from the Resources tab."}
    lines = "\n".join(f"📄 {r.filename}" for r in resources)
    return {"status": "success", "message": f"**Resources in this project:**\n{lines}"}


def _generate_summary(db, folder_id: Optional[int], state: AgentState) -> dict:
    if folder_id is None:
        return {"status": "error", "message": "⚠️ Open a project folder to generate a summary."}

    from rag.chroma_store import get_collection
    from summary_service import generate_summary
    return generate_summary(db, state["user_id"], folder_id, get_collection, _groq, MODEL)


# ─── WEB SEARCH FALLBACK NODE ───────────────────────────────────

def web_search_node(state: AgentState) -> AgentState:
    query = state["user_message"]
    results = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=5):
                results.append(f"**{r['title']}**: {r['body']}")
    except Exception as e:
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
) -> dict:
    """ 
    Main entry point for the chat router, integrated with user memory.
    """
    # 1. Initialize user memory
    memory = UserMemory(user_unique_id, None, MODEL)

    from history_service import context_messages
    buffer = context_messages(db, user_id, folder_id, session_id)

    # 3. Hybrid retrieve context from soul.txt
    memory_context = ""

    # 4. Construct messages from buffer
    history = list(buffer)
    history.append({"role": "user", "content": user_message})

    initial: AgentState = {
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

    if intent == "rag" and folder_id is not None:
        from rag.chroma_store import query_documents
        docs = query_documents(folder_id, user_message, 5)
        final["context_docs"] = docs
        rag_context = "\n\n".join(docs) or "No matching project evidence available."
    if intent in ("general", "rag"):
        memory_context = memory.hybrid_retrieve(user_message)

    async def stream_generator():
        if intent in ("rag", "general") and not final.get("agent_result"):
            from agents.prompts import CHAT_SYSTEM_PROMPT_TEMPLATE
            build = [{"role": "system", "content": CHAT_SYSTEM_PROMPT_TEMPLATE.format(USER_ID=username)}]
            if memory_context or rag_context:
                build.append({"role": "user", "content": json.dumps({
                    "memory": memory_context, "project_excerpts": rag_context,
                })})
            build.extend(history)

            from groq import AsyncGroq
            import os
            async_client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))
            
            try:
                stream = await async_client.chat.completions.create(
                    model=MODEL,
                    messages=build,
                    max_tokens=1024,
                    stream=True
                )
            except Exception as e:
                logging.error("Chat provider failed (%s)", type(e).__name__)
                err_text = "Chat provider unavailable. Please retry."
                async def err_fallback():
                    yield err_text
                stream = err_fallback()
                
            reply_acc = ""
            async for chunk in stream:
                if isinstance(chunk, str):
                    token = chunk
                else:
                    token = chunk.choices[0].delta.content or ""
                if token:
                    reply_acc += token
                    yield token
        else:
            # Pre-generated answer from tool or search
            yield final["final_answer"]

    return {
        "distill": memory.run_distillation,
        "stream":       stream_generator(),
        "final_answer": final["final_answer"], # fallback
        "intent":       intent,
        "context_docs": final.get("context_docs", []),
        "agent_result": final.get("agent_result"),
    }
