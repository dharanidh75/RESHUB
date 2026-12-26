"""
ResHub LangGraph Backend — agents/classifier.py
==============================================
Handles intent classification, routing, and tool call extraction.
"""

import json
import re
from app.agents.document_prompts import BRIEFS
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
    if name == "generate_summary":
        properties["mode"] = {"type": "string", "enum": list(BRIEFS)}
    return {"type": "function", "function": {
        "name": name, "description": TOOL_DESCRIPTIONS[name],
        "parameters": {"type": "object", "properties": properties,
                       "required": [arg] if arg else [], "additionalProperties": False},
    }}


TOOLS = [tool_schema(name, arg) for name, arg in TOOL_REQUIRED_ARG.items()]


def batch_tool():
    # Inline the item schema for providers that cannot resolve local JSON references.
    schema = CreateBatch.model_json_schema()
    schema["properties"]["actions"]["items"] = schema.pop("$defs")["Creation"]
    return {"type": "function", "function": {
        "name": "create_batch", "description": TOOL_DESCRIPTIONS["create_batch"],
        "parameters": schema,
    }}


BATCH_TOOL = batch_tool()
TOOLS.append(BATCH_TOOL)


def parse_creations(calls):
    if len(calls) == 1 and calls[0].function.name == "create_batch":
        return CreateBatch.model_validate_json(calls[0].function.arguments)
    actions = []
    for entry in calls:
        call = entry.function
        if call.name not in {"create_folder", "create_note", "create_todo"}:
            raise ValueError("Only creations can be grouped")
        key = TOOL_REQUIRED_ARG[call.name]
        args = json.loads(call.arguments)
        if not isinstance(args, dict) or set(args) != {key}:
            raise ValueError("Invalid creation arguments")
        actions.append({"kind": call.name, "name": args[key]})
    return CreateBatch(actions=actions)


_FOLDER_WITH_TASKS = re.compile(
    r"\b(?:create|make)\s+(?:an?\s+)?(?:new\s+)?folder\b.*?"
    r"\b(?:and|with|then)\b.*?\b(?:tasks?|to[- ]?dos?)\b", re.I | re.S,
)


# Only unambiguous whole-project requests can skip model-based intent selection.
_SUMMARY = re.compile(
    r"(?:(?:i(?:'ve|v'e| have) uploaded (?:some |several |\d+ )?(?:files|pdfs|documents)"
    r"(?: in (?:this|the) (?:folder|project))?[,.]? (?:(?:just )?read them and )?)?"
    r"(?:you are asked to |can you |could you )?(?:please )?)"
    r"(?:(?:generate|create|give|write|provide|make|show)(?: me)? )?"
    r"(?:a |an |the )?(?:(?P<mode>quick|brief|detailed|technical|literature review|"
    r"comparative|research gap|progress report|exam note) )?"
    r"(?:summary(?: (?:of|on|for))?|summari[sz]e)"
    r"(?: (?:them|these|everything|(?:(?:all|the|my|these|this|uploaded|\d+) )*"
    r"(?:files|pdfs|documents|resources|project|folder)))?[.!?]*", re.I,
)


_COMPARE_UPLOADS = re.compile(
    r"(?:(?:can|could|would) you )?(?:please )?"
    r"(?:compare|contrast|compare and contrast|(?:show |give me )?(?:the )?differences between) "
    r"(?:(?:all|of|the|my|these|those|uploaded|indexed|research|both|\d+) ){0,8}"
    r"(?:papers|files|pdfs|documents|articles|studies|resources|uploads)"
    r"(?: (?:i(?:'ve| have)? uploaded|in (?:this|the) (?:project|folder)|with each other))?"
    r"(?: please)?[.!?]*", re.I,
)


def project_summary_mode(text):
    if _COMPARE_UPLOADS.fullmatch(" ".join(text.split())):
        return "comparative"
    match = _SUMMARY.fullmatch(" ".join(text.lower().replace("’", "'").split()))
    if match:
        mode = match["mode"] or "detailed"
        return "quick" if mode == "brief" else mode.replace(" ", "-")


_INVENTORY = re.compile(
    r"(?:(?:please |can you |could you )?(?:list|show|name|count)(?: me)?|"
    r"what(?: are| re)?|which|how many|are|do you see|can you see|"
    r"i(?: have|ve)? uploaded(?: \d+)?) "
    r"(?:(?:all|the|my|these|uploaded|indexed|project|any) ){0,4}"
    r"(?:files?|filenames?|pdfs?|documents?|resources?|uploads?)"
    r"(?: (?:do you have|you have|can you see|do you see|have i uploaded|"
    r"did i upload|i uploaded|are indexed|indexed|are there|are available|"
    r"and (?:each of them|they|all of them) (?:are|is) indexed))?"
    r"(?: (?:here|(?:in|inside) (?:this|the|my) (?:folder|project)))?"
    r"(?: (?:mate|man|please))?"
)


def asks_for_inventory(text):
    # Full-match to leave questions about file contents and compound actions alone.
    words = re.sub(r"['’]", "", text.casefold())
    words = " ".join(words.strip(" ?!.,").split())
    return _INVENTORY.fullmatch(words) is not None


def classify_and_route(state: dict) -> dict:
    def route(intent, answer="", tool=None, arg=None, args=None):
        return {**state, "intent": intent, "pending_tool": tool, "pending_arg": arg,
                "tool_args": args or {}, "final_answer": answer}

    if _is_greeting(state["user_message"]):
        return route("greeting", "Hi! How can I help with your research?")

    text = state["user_message"].strip()
    if state.get("folder_id") is not None:
        if asks_for_inventory(text):
            return route("tool_call", tool="list_resources")
        mode = project_summary_mode(text)
        if mode:
            return route("tool_call", tool="generate_summary", args={"mode": mode})
    compound = _FOLDER_WITH_TASKS.search(text)
    incomplete = route("pending", "Please confirm the folder name and task titles. Nothing was created.")
    providers = state.get("providers") or AssistantProviders()
    messages = [{"role": "system", "content": SYSTEM_PROMPT}, *state["messages"][-5:]]
    msg = providers.complete(
        model=MODEL, tools=TOOLS, tool_choice="auto", temperature=0, max_tokens=1600,
        messages=messages,
    ).choices[0].message
    clarify = route("pending", "Please specify one action and its target.")
    if msg.tool_calls:
        calls = msg.tool_calls
        if compound and len(calls) == 1 and calls[0].function.name in {"create_folder", "create_todo"}:
            # Retry planning once before any mutation, even on single-call models.
            calls = providers.complete(
                model=MODEL, tools=[BATCH_TOOL], tool_choice="auto", temperature=0,
                max_tokens=1600, messages=messages,
            ).choices[0].message.tool_calls
            if not calls:
                return incomplete
        if compound or len(calls) != 1 or calls[0].function.name == "create_batch":
            if len(calls) > 21:
                return clarify
            try:
                batch = parse_creations(calls)
            except (TypeError, ValueError):
                return incomplete if compound else clarify
            if compound and (batch.actions[0].kind != "create_folder" or
                             not any(a.kind == "create_todo" for a in batch.actions)):
                return incomplete
            return route("tool_call", tool="create_batch", args=batch.model_dump())
        call = msg.tool_calls[0].function
        if call.name not in TOOL_REQUIRED_ARG:
            return clarify
        try:
            args = json.loads(call.arguments)
        except (TypeError, ValueError):
            return clarify
        key = TOOL_REQUIRED_ARG[call.name]
        if call.name == "generate_summary" and isinstance(args, dict) and set(args) == {"mode"}:
            if not isinstance(args["mode"], str) or args["mode"] not in BRIEFS:
                return clarify
            return route("tool_call", tool=call.name, args=args)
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

