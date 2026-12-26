"""
ResHub LangGraph Backend — agents/classifier.py
==============================================
Handles intent classification, routing, and tool call extraction.
"""

import json
import re
from app.core.settings import MODEL
from app.integrations.providers import AssistantProviders
from app.agents.prompts import SYSTEM_PROMPT, TOOL_DESCRIPTIONS
from app.schemas.agent import Route
from app.schemas.action import CreateBatch
from pydantic import ValidationError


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


ARG_LIMITS = {"folder_name": 200, "todo_name": 500, "note_title": 300}


def tool_schema(name, arg):
    properties = {arg: {"type": "string", "maxLength": ARG_LIMITS[arg]}} if arg else {}
    return {"type": "function", "function": {
        "name": name, "description": TOOL_DESCRIPTIONS[name],
        "parameters": {"type": "object", "properties": properties,
                       "required": [arg] if arg else [], "additionalProperties": False},
    }}


TOOLS = [tool_schema(name, arg) for name, arg in TOOL_REQUIRED_ARG.items()]


# Only bypass the model for explicit commands with two unambiguous names.
_FOLDER_TASK = re.compile(
    r"(?:please\s+)?(?:create|make)\s+(?:an?\s+)?folder\s+(?:(?:named|called)\s+)?"
    r"(?P<folder>[\w-]+)\s+and\s+(?:then\s+)?(?:create|add)\s+(?:an?\s+)?"
    r"(?:to[- ]?do|task)\s+(?:in\s+(?:it|that|there)(?:\s+folder)?\s+)?"
    r"(?:as|named|called)\s+(?P<task>[\w-]+)[.!]?", re.I,
)
_FOLDER_WITH_TASKS = re.compile(
    r"\b(?:create|make)\s+(?:an?\s+)?(?:new\s+)?folder\b.*?"
    r"\b(?:and|with|then)\b.*?\b(?:tasks?|to[- ]?dos?)\b", re.I | re.S,
)


def classify_and_route(state: dict) -> dict:
    def route(intent, answer="", tool=None, arg=None, args=None):
        return {**state, "intent": intent, "pending_tool": tool, "pending_arg": arg,
                "tool_args": args or {}, "final_answer": answer}

    if _is_greeting(state["user_message"]):
        return route("greeting", "Hi! How can I help with your research?")

    text = state["user_message"].strip()
    compound = _FOLDER_WITH_TASKS.search(text)
    incomplete = route("pending", "Please confirm the folder name and task titles. Nothing was created.")
    match = _FOLDER_TASK.fullmatch(text)
    if match:
        try:
            batch = CreateBatch(actions=[
                {"kind": "create_folder", "name": match["folder"]},
                {"kind": "create_todo", "name": match["task"]},
            ])
        except ValidationError:
            return incomplete
        return route("tool_call", tool="create_batch", args=batch.model_dump())

    providers = state.get("providers") or AssistantProviders()
    msg = providers.complete(
        model=MODEL, tools=TOOLS, tool_choice="auto", temperature=0, max_tokens=1600,
        messages=[{"role": "system", "content": SYSTEM_PROMPT}, *state["messages"][-5:]],
    ).choices[0].message
    clarify = route("pending", "Please specify one action and its target.")
    if msg.tool_calls:
        if len(msg.tool_calls) != 1:
            if len(msg.tool_calls) > 21:
                return clarify
            actions = []
            for entry in msg.tool_calls:
                call = entry.function
                if call.name not in {"create_folder", "create_note", "create_todo"}:
                    return route("pending", "Only creations can be grouped. Nothing was changed.")
                key = TOOL_REQUIRED_ARG[call.name]
                try:
                    args = json.loads(call.arguments)
                except (TypeError, ValueError):
                    return clarify
                if not isinstance(args, dict) or set(args) != {key}:
                    return clarify
                actions.append({"kind": call.name, "name": args[key]})
            try:
                batch = CreateBatch(actions=actions)
            except ValidationError:
                return clarify
            if compound and (batch.actions[0].kind != "create_folder" or
                             not any(a.kind == "create_todo" for a in batch.actions)):
                return incomplete
            return route("tool_call", tool="create_batch", args=batch.model_dump())
        if compound:
            return incomplete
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
            if not isinstance(value, str) or not value.strip() or len(value.strip()) > ARG_LIMITS[key]:
                return route("pending", _pending_question(call.name, key), call.name, key)
            args[key] = value.strip()
        return route("tool_call", tool=call.name, arg=key, args=args)

    try:
        intent = Route.model_validate_json(msg.content or "").intent
    except (ValidationError, TypeError):
        return route("rag" if state.get("folder_id") is not None else "general")
    if intent == "clarify":
        return clarify
    if intent == "search":
        return route("search")
    if intent == "general":
        return route("general")
    return route("rag")


def _pending_question(tool: str, arg: str) -> str:
    MAP = {
        ("create_folder",   "folder_name"): "What should the folder be named?",
        ("navigate_folder", "folder_name"): "Which folder would you like to open?",
        ("archive_folder",  "folder_name"): "Which folder would you like to archive?",
        ("delete_folder",   "folder_name"): "Which folder would you like to delete?",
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

