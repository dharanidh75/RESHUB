"""Allow one complete Markdown fence without accepting surrounding prose."""
import re


def unwrap_json(text):
    match = re.fullmatch(r"\s*```(?:json)?\s*(\{.*\})\s*```\s*", text, re.I | re.S)
    return match[1] if match else text
