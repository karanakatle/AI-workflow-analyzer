from __future__ import annotations

from pathlib import Path

from src.models.artifacts import ExtractionArtifact, IngestionArtifact, LowConfidenceItem, TableRecord, TextBlock
from src.utils.pdf import extract_document_content, likely_diagram_page
from src.utils.text import detect_entities, extract_candidate_ocr_lines, normalize_whitespace, sentence_chunks


def _looks_like_metadata_blob(text: str) -> bool:
    if not text:
        return True
    angle_brackets = text.count("<") + text.count(">")
    slash_tags = text.count("</") + text.count("/>")
    xml_markers = text.lower().count("rdf:") + text.lower().count("xmp") + text.lower().count("uuid:")
    total = max(1, len(text))
    return (angle_brackets / total) > 0.02 or slash_tags >= 3 or xml_markers >= 3


def run(ingestion: IngestionArtifact, settings: dict) -> ExtractionArtifact:
    artifact = ExtractionArtifact(entities={"systems": [], "actions": [], "channels": [], "objects": []})
    for document in ingestion.documents:
        source_path = Path(document.source_path)
        page_payloads = extract_document_content(source_path)
        if not page_payloads:
            artifact.low_confidence_items.append(
                LowConfidenceItem(
                    document_id=document.document_id,
                    page_number=None,
                    issue_type="no_extractable_text",
                    text="No readable text extracted from PDF. OCR/library support is required or manual review is needed.",
                    confidence=0.1,
                    suggested_action="Review source PDF manually or install higher-fidelity extraction tooling.",
                    source_path=document.source_path,
                )
            )
            artifact.extraction_notes.append(
                f"{document.file_name}: no extractable text found with no-install fallback."
            )
            continue

        for page_payload in page_payloads:
            raw_text = page_payload["text"]
            normalized_text = normalize_whitespace(raw_text)
            if not normalized_text:
                artifact.low_confidence_items.append(
                    LowConfidenceItem(
                        document_id=document.document_id,
                        page_number=page_payload["page_number"],
                        issue_type="empty_page_extraction",
                        text="No readable text extracted from page.",
                        confidence=0.15,
                        suggested_action="Review page manually or check OCR quality.",
                        source_path=document.source_path,
                    )
                )
                continue
            if _looks_like_metadata_blob(normalized_text):
                artifact.low_confidence_items.append(
                    LowConfidenceItem(
                        document_id=document.document_id,
                        page_number=page_payload["page_number"],
                        issue_type="metadata_heavy_extraction",
                        text="Extracted content appears to be PDF metadata rather than business workflow text.",
                        confidence=0.2,
                        suggested_action="Use page-level review or exclude metadata-only pages from workflow modeling.",
                        source_path=document.source_path,
                    )
                )
                artifact.extraction_notes.append(
                    f"{document.file_name} page {page_payload['page_number']}: extraction returned metadata-heavy content and was excluded."
                )
                continue

            confidence = 0.9 if page_payload["method"] in {"pdfplumber_text", "pdftotext"} else 0.72
            lines_for_entities = raw_text
            if page_payload["method"].startswith("tesseract_image"):
                candidates, rejected = extract_candidate_ocr_lines(raw_text)
                if not candidates:
                    artifact.low_confidence_items.append(
                        LowConfidenceItem(
                            document_id=document.document_id,
                            page_number=page_payload["page_number"],
                            issue_type="ocr_noise_only",
                            text="OCR returned text, but no workflow-like lines passed cleanup.",
                            confidence=0.25,
                            suggested_action="Crop the screenshot tighter around the flow or review manually.",
                            source_path=document.source_path,
                        )
                    )
                    continue
                for candidate in candidates[:25]:
                    line_confidence = 0.8 if any(word in candidate.lower() for word in ("customer", "atm", "check", "deposit", "balance", "fraud", "image", "posting")) else 0.7
                    artifact.text_blocks.append(
                        TextBlock(
                            document_id=document.document_id,
                            page_number=page_payload["page_number"],
                            text=candidate,
                            block_type="ocr_candidate",
                            confidence=line_confidence,
                            extraction_method=page_payload["method"],
                            source_path=document.source_path,
                        )
                    )
                for rejected_line in rejected[:15]:
                    artifact.low_confidence_items.append(
                        LowConfidenceItem(
                            document_id=document.document_id,
                            page_number=page_payload["page_number"],
                            issue_type="ocr_rejected_line",
                            text=rejected_line,
                            confidence=0.4,
                            suggested_action="Ignored as likely UI or OCR noise unless a human wants to restore it.",
                            source_path=document.source_path,
                        )
                    )
                lines_for_entities = "\n".join(candidates)
            else:
                block_type = "diagram_page" if likely_diagram_page(raw_text) else "text_block"
                artifact.text_blocks.append(
                    TextBlock(
                        document_id=document.document_id,
                        page_number=page_payload["page_number"],
                        text=normalized_text,
                        block_type=block_type,
                        confidence=confidence,
                        extraction_method=page_payload["method"],
                        source_path=document.source_path,
                    )
                )

            entities = detect_entities(lines_for_entities)
            for key, values in entities.items():
                artifact.entities.setdefault(key, [])
                artifact.entities[key].extend(values)

            table_rows = []
            for table in page_payload.get("tables", []):
                normalized_rows = []
                for row in table:
                    cleaned_row = [normalize_whitespace(cell or "") for cell in row if normalize_whitespace(cell or "")]
                    if cleaned_row:
                        normalized_rows.append(cleaned_row)
                if normalized_rows:
                    table_rows.extend(normalized_rows)
            if table_rows:
                artifact.tables.append(
                    TableRecord(
                        document_id=document.document_id,
                        page_number=page_payload["page_number"],
                        title=f"{document.file_name} page {page_payload['page_number']} table",
                        rows=table_rows[:50],
                        confidence=0.78,
                        source_path=document.source_path,
                    )
                )

            review_source = lines_for_entities if page_payload["method"].startswith("tesseract_image") else raw_text
            for chunk in sentence_chunks(review_source)[:40]:
                chunk_conf = confidence if len(chunk) > 25 else confidence - 0.15
                if chunk_conf < settings["review_confidence_threshold"]:
                    artifact.low_confidence_items.append(
                        LowConfidenceItem(
                            document_id=document.document_id,
                            page_number=page_payload["page_number"],
                            issue_type="low_confidence_text",
                            text=chunk,
                            confidence=max(0.1, round(chunk_conf, 2)),
                            suggested_action="Confirm wording before using it in workflow reconstruction.",
                            source_path=document.source_path,
                        )
                    )

    for key in artifact.entities:
        artifact.entities[key] = sorted(set(artifact.entities[key]))
    return artifact
