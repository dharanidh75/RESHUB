import json
import logging

from app.agents.document_prompts import SYSTEM, BRIEFS
from app.core.errors import ServiceError
from app.core.settings import MODEL
from app.integrations.providers import collection_for as project_collection, completion
from app.rag.evidence import active_filter
from app.repositories.document import inputs
from app.schemas.model_json import unwrap_json
from app.services.export import export_report
from app.services.extracts import extract_report, highlights
from app.schemas.document import Outline, Report
from app.services.folder import FolderService, MissingFolder

logger = logging.getLogger(__name__)
LIMIT = 16
GROUP = 10


def evidence(db, owner, folder_id, collection_for, *, compare=False):
    notes, files = inputs(db, owner, folder_id, LIMIT, files_only=compare)
    sources = {}
    labels = {}
    partial = len(notes) > LIMIT or len(files) > LIMIT or any(not f.indexed for f in files)

    def add(label, text):
        nonlocal partial
        text = " ".join((text or "").split())
        if text:
            index = len(sources) + 1
            sources[index] = text[:1200]
            labels[index] = " ".join(label.split())[:180]
            partial |= len(text) > 1200

    for key, title, body in notes[:LIMIT]:
        add(f"Note {key} · {title}", body or title)
    names = {f.id: f.filename for f in files[:LIMIT] if f.indexed}
    if compare and len(files) > LIMIT:
        raise ServiceError(422, f"Compare up to {LIMIT} uploads at once in a smaller folder.")
    if compare and len(names) < 2:
        raise ServiceError(422, "A comparison needs at least two indexed files in this folder.")
    if names:
        collection = collection_for(folder_id)
        # Share the excerpt budget so a large first file cannot crowd out the rest.
        quota = 24 // len(names)
        for key, name in names.items():
            data = collection.get(where=active_filter([key]), limit=quota + 1,
                                  include=["documents", "metadatas"])
            rows = list(zip(data.get("documents") or [], data.get("metadatas") or []))
            partial |= not rows or len(rows) > quota
            passages = []
            for text, meta in rows[:quota]:
                if not meta or meta.get("resource_id") != key or not text or not text.strip():
                    partial = True
                    continue
                if compare:
                    passages.append(" ".join(text.split()))
                else:
                    add(f"{name} · chunk {meta.get('chunk', '?')}", text)
            if passages:
                # Preserve one source ID per file, sharing the input budget across chunks.
                budget = min(3600, 14400 // len(names)) // len(passages)
                partial |= any(len(t) > budget for t in passages)
                index = len(sources) + 1
                sources[index] = "\n".join(t[:budget] for t in passages)
                labels[index] = f"File {key} · " + " ".join(name.split())[:150]
    if compare and len(sources) != len(files):
        raise ServiceError(422, "Some uploads have no searchable text. Check indexing before comparing all files.")
    return sources, labels, partial


class ReportBuilder:
    def __init__(self, complete, model):
        self.complete, self.model = complete, model

    def outline(self, sources, brief):
        try:
            reply = self.complete(
                model=self.model, temperature=0.1, max_tokens=3600,
                response_format={"type": "json_object"},
                messages=[{"role": "system", "content": SYSTEM + "\n" + brief},
                          {"role": "user", "content": json.dumps(sources, ensure_ascii=False)}])
            outline = Outline.model_validate_json(unwrap_json(reply.choices[0].message.content or ""))
            for section in outline.sections:
                for item in section.findings:
                    if item.source not in sources or item.quote not in sources[item.source]:
                        raise ValueError("Invalid citation")
            return outline.sections
        except Exception as exc:
            logger.warning("report_generation_failed error=%s", type(exc).__name__)
            raise ServiceError(502, "Unable to verify generated content. Please retry.") from exc

    def build(self, sources, labels, partial, mode):
        original = sources
        brief = BRIEFS[mode]
        if mode != "comparative" and len(sources) > GROUP:
            reduced = {}
            entries = list(sources.items())
            for start in range(0, len(entries), GROUP):
                group = dict(entries[start:start + GROUP])
                for section in self.outline(group, brief + " Extract key evidence in one section."):
                    for item in section.findings:
                        reduced.setdefault(item.source, []).append(item.quote)
            sources = {i: " ".join(quotes) for i, quotes in reduced.items()}
        sections = self.outline(sources, brief)
        if any(f.quote not in original[f.source] for section in sections for f in section.findings):
            raise ServiceError(502, "Unable to verify original citations. Please retry.")
        if mode == "quick":
            sections = sections[:1]
            sections[0].findings = sections[0].findings[:3]
        used = sorted({f.source for s in sections for f in s.findings})
        if mode == "comparative" and set(used) != set(original):
            raise ServiceError(502, "The comparison omitted a source.")
        return Report(mode=mode, sections=sections, partial=partial,
                      references={i: labels[i] for i in used})


def prepare_document(db, owner, folder_id, mode="detailed", collection_for=project_collection,
                     complete=completion, model=MODEL, *, fmt=None):
    folders = FolderService(db, owner)
    try:
        folders.get(folder_id)
        sources, labels, partial = evidence(db, owner, folder_id, collection_for, compare=mode == "comparative")
        if not sources:
            raise ServiceError(422, "Add notes or wait for searchable resources first.")
        if fmt:
            report = export_report(sources, labels, partial, mode, fmt, complete, model)
            return folders.get(folder_id), report
        if mode == "quick" and len(sources) > GROUP:
            # Keep one representative passage per document in a single model request.
            chosen = list(highlights(sources, labels))[:GROUP]
            sources = {key: sources[key] for key, _ in chosen}
            partial = True
        try:
            report = ReportBuilder(complete, model).build(sources, labels, partial, mode)
        except ServiceError as exc:
            if exc.status != 502:
                raise
            report = extract_report(sources, labels, mode)
        return folders.get(folder_id), report
    except MissingFolder as exc:
        raise ServiceError(404, "Folder not found") from exc
