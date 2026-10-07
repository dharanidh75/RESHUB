"""
ResHub LangGraph Backend — agents/classifier.py
==============================================
Handles intent classification, routing, and tool call extraction.
"""

import os
import json
from dotenv import load_dotenv
from groq import Groq
from agents.prompts import SYSTEM_PROMPT, CHAT_SYSTEM_PROMPT_TEMPLATE

load_dotenv()

# Groq Client & Model Config
_groq = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "openai/gpt-oss-20b"

# ─── TOOL DEFINITIONS ──────────────────────────────────────────

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "create_folder",
            "description": "Create a new project folder.",
            "parameters": {
                "type": "object",
                "properties": {"folder_name": {"type": "string"}},
                "required": ["folder_name"],
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "navigate_folder",
            "description": "Open / navigate into an existing folder.",
            "parameters": {
                "type": "object",
                "properties": {"folder_name": {"type": "string"}},
                "required": ["folder_name"],
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_todo",
            "description": "Add a new todo / task item in the current folder.",
            "parameters": {
                "type": "object",
                "properties": {"todo_name": {"type": "string"}},
                "required": ["todo_name"],
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_todo",
            "description": "Delete an existing todo item by its name.",
            "parameters": {
                "type": "object",
                "properties": {"todo_name": {"type": "string"}},
                "required": ["todo_name"],
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_resources",
            "description": "List all uploaded resources/documents in the current folder.",
        }
    },
    {
        "type": "function",
        "function": {
            "name": "archive_folder",
            "description": "Archive an existing project folder by its name.",
            "parameters": {
                "type": "object",
                "properties": {"folder_name": {"type": "string"}},
                "required": ["folder_name"],
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_folder",
            "description": "Delete a project folder by its name. This is a destructive action.",
            "parameters": {
                "type": "object",
                "properties": {"folder_name": {"type": "string"}},
                "required": ["folder_name"],
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "generate_summary",
            "description": "Generate a structured document/PDF summary of the project.",
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_note",
            "description": "Create a new note in the current folder.",
            "parameters": {
                "type": "object",
                "properties": {"note_title": {"type": "string"}},
                "required": ["note_title"],
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_note",
            "description": "Delete an existing note by its title.",
            "parameters": {
                "type": "object",
                "properties": {"note_title": {"type": "string"}},
                "required": ["note_title"],
            }
        }
    },
]

# Required arg per tool — drives pending-state validation
TOOL_REQUIRED_ARG: dict[str, str | None] = {
    "create_folder":    "folder_name",
    "navigate_folder":  "folder_name",
    "archive_folder":   "folder_name",
    "delete_folder":    "folder_name",
    "create_todo":      "todo_name",
    "delete_todo":      "todo_name",
    "create_note":      "note_title",
    "delete_note":      "note_title",
    "list_resources":   None,
    "generate_summary": None,
}


def classify_and_route(state: dict) -> dict:
    """
    Classifies the user's intent and routes to either a tool call,
    a RAG query, a greeting, or requests missing tool arguments.
    """
    messages = list(state["messages"])

    # If pending, inject reminder so LLM treats latest reply as the missing arg
    if state.get("pending_tool"):
        reminder = {
            "role": "system",
            "content": (
                f"PENDING STATE: You previously asked for '{state['pending_arg']}' "
                f"required by '{state['pending_tool']}'. "
                "The user's latest message IS that answer — extract it and call the tool now."
            ),
        }
        messages = messages[:-1] + [reminder, messages[-1]]

    username = state.get("username", "user")
    chat_sys = CHAT_SYSTEM_PROMPT_TEMPLATE.format(USER_ID=username)
    sys_msg = f"{SYSTEM_PROMPT}\n\n{chat_sys}"

    if state.get("memory_context"):
        sys_msg += f"\n\n[What you know about {username} — only use if relevant]\n{state['memory_context']}"

    if state.get("rag_context"):
        sys_msg += f"\n\n[Retrieved resource context]:\n{state['rag_context']}"
        
    groq_messages = [{"role": "system", "content": sys_msg}]
    for m in messages:
        groq_messages.append({"role": m["role"], "content": m["content"]})

    try:
        resp = _groq.chat.completions.create(
            model=MODEL,
            messages=groq_messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.1
        )
        msg = resp.choices[0].message
    except Exception as e:
        error_msg = str(e).lower()
        if "brave_search" in error_msg or "tool_use_failed" in error_msg:
            # Catch LLaMA 3.1 hallucinated brave_search and force RAG
            return {
                **state,
                "intent": "rag",
                "pending_tool": None,
                "pending_arg": None,
                "tool_args": {},
                "final_answer": ""
            }
        raise e

    # ── Tool-call path ────────────────────────────────────────────────
    if msg.tool_calls:
        tc = msg.tool_calls[0]
        tool_name = tc.function.name
        args = json.loads(tc.function.arguments)

        req = TOOL_REQUIRED_ARG.get(tool_name)

        # Validation — missing required arg → pending state
        if req and not str(args.get(req, "")).strip():
            question = _pending_question(tool_name, req)
            return {
                **state,
                "intent":       "pending",
                "pending_tool": tool_name,
                "pending_arg":  req,
                "tool_args":    args,
                "final_answer": question,
            }

        return {
            **state,
            "intent":       "tool_call",
            "pending_tool": tool_name,   # carried to executor
            "pending_arg":  req,
            "tool_args":    args,
            "final_answer": "",
        }

    # ── Direct text reply ─────────────────────────────────────────────
    reply = msg.content or ""

    # Decide if this needs a web search (LLM said it doesn't know + no RAG)
    needs_search = (
        not state.get("rag_context")
        and any(phrase in reply.lower() for phrase in [
            "i don't know", "i'm not sure", "no information",
            "cannot find", "not available", "outside my knowledge",
        ])
    )

    intent = "search" if needs_search else ("greeting" if _is_greeting(state["user_message"]) else "rag")

    return {
        **state,
        "intent":       intent,
        "pending_tool": None,
        "pending_arg":  None,
        "tool_args":    {},
        "final_answer": reply,
    }


def _pending_question(tool: str, arg: str) -> str:
    MAP = {
        ("create_folder",   "folder_name"): "What should the folder be named?",
        ("navigate_folder", "folder_name"): "Which folder would you like to open?",
        ("archive_folder",  "folder_name"): "Which folder would you like to archive?",
        ("delete_folder",   "folder_name"): "Which folder would you like to permanently delete?",
        ("create_todo",     "todo_name"):   "What should the todo item be called?",
        ("delete_todo",     "todo_name"):   "Which todo should be deleted?",
        ("create_note",     "note_title"):  "What should the note title be?",
        ("delete_note",     "note_title"):  "Which note would you like to delete?",
    }
    return MAP.get((tool, arg), f"Please provide the `{arg}`.")


def _is_greeting(text: str) -> bool:
    return text.strip().lower() in {
        "hi", "hello", "hey", "good morning", "good evening", "howdy", "thanks", "thank you"
    }
