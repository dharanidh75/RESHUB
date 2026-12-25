"""
ResHub LangGraph Backend — agents/classifier.py
==============================================
Handles intent classification, routing, and tool call extraction.
"""

import os
import json
from dotenv import load_dotenv
from groq import Groq
from agents.prompts import SYSTEM_PROMPT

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
    def route(intent, answer="", tool=None, arg=None, args=None):
        return {**state, "intent": intent, "pending_tool": tool, "pending_arg": arg,
                "tool_args": args or {}, "final_answer": answer}

    if _is_greeting(state["user_message"]):
        return route("greeting", "Hi! How can I help with your research?")

    msg = _groq.chat.completions.create(
        model=MODEL, tools=TOOLS, tool_choice="auto", temperature=0,
        messages=[{"role": "system", "content": SYSTEM_PROMPT}, *state["messages"][-5:]],
    ).choices[0].message
    clarify = route("pending", "Please specify one action and its target.")
    if msg.tool_calls:
        if len(msg.tool_calls) != 1:
            return clarify
        call = msg.tool_calls[0].function
        if call.name not in TOOL_REQUIRED_ARG:
            return clarify
        try:
            args = json.loads(call.arguments)
        except (TypeError, ValueError):
            return clarify
        key = TOOL_REQUIRED_ARG[call.name]
        if not isinstance(args, dict) or set(args) - ({key} if key else set()):
            return clarify
        if key:
            value = args.get(key)
            if not isinstance(value, str) or not value.strip():
                return route("pending", _pending_question(call.name, key), call.name, key)
            args[key] = value.strip()
        return route("tool_call", tool=call.name, arg=key, args=args)

    try:
        data = json.loads(msg.content or "")
    except ValueError:
        data = {}
    intent = data.get("intent") if isinstance(data, dict) else None
    if intent == "clarify":
        return clarify
    if intent == "search":
        return route("search")
    if intent == "general":
        return route("general")
    # Invalid model output never triggers a workspace mutation.
    return route("rag" if state.get("folder_id") is not None else "general")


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

