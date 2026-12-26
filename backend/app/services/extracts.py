"""Rank verbatim passages within each document, without another provider call."""
from collections import Counter, defaultdict
import re

from app.schemas.document import Finding, Report, Section


def terms(sentence):
    return set(re.findall(r"[^\W\d_]{5,}", sentence.casefold()))


def highlights(sources, labels):
    groups = defaultdict(list)
    for key, text in sources.items():
        document = labels[key].rsplit(" · chunk ", 1)[0]
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
            if len(sentence) > 180:
                sentence = sentence[:181].rsplit(" ", 1)[0][:180]
            if sentence.strip():
                groups[document].append((key, sentence.strip()))
    for rows in groups.values():
        counts = Counter(word for _, sentence in rows for word in terms(sentence))

        def score(row):
            sentence = row[1]
            words = terms(sentence)
            return (sentence.endswith((".", "!", "?")) and len(sentence) >= 40,
                    sum(counts[w] for w in words) / max(len(words), 1)**0.5, len(sentence))

        yield max(rows, key=score)


def extract_report(sources, labels, mode):
    limit = 3 if mode == "quick" else 24
    findings = [Finding(source=i, text=text, quote=text)
                for i, text in list(highlights(sources, labels))[:limit]]
    sections = [Section(heading="Source excerpts · AI summary unavailable", findings=findings[i:i+4])
                for i in range(0, len(findings), 4)]
    return Report(mode=mode, sections=sections, partial=True,
                  references={f.source: labels[f.source] for f in findings})
