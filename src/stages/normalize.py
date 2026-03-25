from __future__ import annotations

from collections import defaultdict

from src.models.artifacts import CanonicalArtifact, CanonicalStep, ExtractionArtifact, MappingRecord, SourceRef
from src.utils.text import normalize_whitespace


def _canonicalize(text: str, synonyms: dict[str, list[str]]) -> tuple[str, float]:
    lowered = text.lower()
    for canonical, aliases in synonyms.items():
        values = [canonical, *aliases]
        for value in values:
            if value.lower() in lowered:
                return canonical, 0.92 if value == canonical else 0.86
    words = text.split()
    trimmed = " ".join(words[:6]).strip().title()
    return trimmed or "Unknown Step", 0.72


def run(extraction: ExtractionArtifact, synonyms: dict[str, list[str]]) -> CanonicalArtifact:
    artifact = CanonicalArtifact(canonical_entities=extraction.entities.copy())
    grouped_steps: dict[str, list[tuple[str, SourceRef, float]]] = defaultdict(list)
    first_seen_order: dict[str, int] = {}
    sequence = 0

    for block in extraction.text_blocks:
        if block.block_type == "ocr_candidate":
            candidates = [block.text]
        else:
            candidates = [segment for segment in block.text.split(".") if segment.strip()]
        for candidate in candidates[:18]:
            normalized = normalize_whitespace(candidate)
            if len(normalized) < 8:
                continue
            canonical, confidence = _canonicalize(normalized, synonyms)
            if canonical not in first_seen_order:
                first_seen_order[canonical] = sequence
                sequence += 1
            source = SourceRef(
                document_id=block.document_id,
                file_name=block.source_path.split("/")[-1],
                source_path=block.source_path,
                page_number=block.page_number,
                extraction_method=block.extraction_method,
            )
            grouped_steps[canonical].append((normalized, source, confidence))
            artifact.mappings.append(
                MappingRecord(
                    original=normalized,
                    mapped_to=canonical,
                    confidence=confidence,
                    source=source,
                )
            )

    for canonical, variants in grouped_steps.items():
        unique_variants = sorted({variant for variant, _, _ in variants})
        sources = [source for _, source, _ in variants[:8]]
        avg_conf = round(sum(conf for _, _, conf in variants) / max(1, len(variants)), 2)
        artifact.canonical_steps.append(
            CanonicalStep(
                canonical_step=canonical,
                variants=unique_variants[:10],
                sources=sources,
                confidence=avg_conf,
                first_seen_order=first_seen_order.get(canonical, 0),
            )
        )
        if avg_conf < 0.75:
            artifact.conflicts.append(f"Low-confidence canonical mapping for step: {canonical}")

    artifact.assumptions.append(
        "Canonical mappings are rule-based in v1 and may require human review for domain-specific abbreviations."
    )
    artifact.canonical_steps.sort(key=lambda item: item.first_seen_order)
    return artifact
