"""Build format-specific exports from a bounded, source-balanced passage list."""
from collections import defaultdict
from itertools import zip_longest
import json
import logging
import re

from app.agents.document_prompts import BRIEFS, EXPORT_FORMATS, EXPORT_SYSTEM
from app.core.errors import ServiceError
from app.schemas.document import ExportOutline, Finding, Report, Section
from app.schemas.model_json import unwrap_json

logger = logging.getLogger(__name__)
NOISE = re.compile(r"https?://|www\.|doi:|copyright|all rights reserved|author contributions|"
                   r"designed and implemented the first|acknowledg[e]?ments|arxiv:", re.I)
FOCUS = {
    "technical": r"algorithm|architecture|model|parameter|layer|implement",
    "research-gap": r"limit|future|challenge|unresolved|lack|however",
    "exam-note": r"defined|means|refers|example|consists|\bis\b|\bare\b",
    "literature-review": r"study|research|propose|previous|demonstrate",
    "progress-report": r"completed|planned|remaining|progress|developed",
    "comparative": r"compared|whereas|unlike|versus|method",
}
TARGET = {"docx": 24, "pdf": 18, "ppt": 12, "spreadsheet": 24}


def candidates(sources, labels, mode):
    groups = defaultdict(list)
    seen = set()
    pattern = re.compile(FOCUS.get(mode, r"results?|approach|findings?|method"), re.I)
    for key, text in sources.items():
        group = labels[key].rsplit(" · chunk ", 1)[0]
        for line in re.split(r"(?<=[.!?])\s+|\n+", text):
            if NOISE.search(line) or len(line.split()) < 5:
                continue
            if len(line) > 180:
                line = line[:181].rsplit(" ", 1)[0]
            if len(line) > 180 or (group, line.casefold()) in seen:
                continue
            seen.add((group, line.casefold()))
            rank = (bool(pattern.search(line)), line[0].isupper(), line.endswith((".", "!", "?")))
            groups[group].append((rank, key, line))
    ranked = [sorted(rows, key=lambda row: row[0], reverse=True) for rows in groups.values()]
    ordered = [row for batch in zip_longest(*ranked) for row in batch if row]
    return {i: (key, line) for i, (_, key, line) in enumerate(ordered[:48], 1)}


def export_report(sources, labels, partial, mode, fmt, complete, model):
    passages = candidates(sources, labels, mode)
    if not passages:
        raise ServiceError(422, "No usable passages found. Add more searchable text before exporting.")
    target = min(3 if mode == "quick" else TARGET[fmt], len(passages))
    if mode == "comparative":
        target = max(target, len(sources))
    depth = ("One section, up to three points." if mode == "quick" else
             f"Aim for {target} distinct points across up to six sections of 2–4 points each.")
    prompt = "\n".join((EXPORT_SYSTEM, BRIEFS[mode], EXPORT_FORMATS[fmt], depth))
    try:
        reply = complete(model=model, temperature=0.1, max_tokens=4000,
                         response_format={"type": "json_object"},
                         messages=[{"role": "system", "content": prompt},
                                   {"role": "user", "content": json.dumps(
                                       {i: {"document": labels[key].rsplit(" · chunk ", 1)[0], "passage": line}
                                        for i, (key, line) in passages.items()}, ensure_ascii=False)}])
        outline = ExportOutline.model_validate_json(unwrap_json(reply.choices[0].message.content or ""))
        sections, used = [], set()
        for section in outline.sections:
            items = []
            for point in section.findings:
                if point.source not in passages or point.text.casefold() in used:
                    continue
                key, quote = passages[point.source]
                items.append(Finding(source=key, text=point.text, quote=quote))
                used.add(point.text.casefold())
                if len(used) == target:
                    break
            if items:
                sections.append(Section(heading=section.heading, findings=items))
            if len(used) == target:
                break
        if mode == "comparative" and {f.source for s in sections for f in s.findings} != set(sources):
            raise ValueError("Missing source")
        if len(used) < min(target, max(6, target // 2)):
            raise ValueError("Insufficient distinct findings")
    except Exception as exc:
        logger.warning("export_extracts_used format=%s error=%s", fmt, type(exc).__name__)
        partial = True
        items = [Finding(source=k, text=line, quote=line) for k, line in list(passages.values())[:target]]
        width = 2 if fmt == "ppt" and target <= 12 else 4
        sections = [Section(heading=f"{mode.replace('-', ' ').title()} · Source excerpts {i//width+1}",
                            findings=items[i:i+width]) for i in range(0, len(items), width)]
    refs = {item.source: labels[item.source] for section in sections for item in section.findings}
    if mode == "comparative" and set(refs) != set(sources):
        raise ServiceError(422, "Insufficient evidence to compare all files. Check searchable text.")
    return Report(mode=mode, sections=sections, references=refs, partial=partial,
                  extractive=all(f.text == f.quote for s in sections for f in s.findings))
