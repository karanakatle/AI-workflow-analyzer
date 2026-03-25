from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from src.models.artifacts import DocumentRecord, IngestionArtifact, PageRecord
from src.utils.pdf import detect_pdf_type, estimate_page_count


SUPPORTED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}


def run(input_folder: Path) -> IngestionArtifact:
    files = sorted(path for path in input_folder.iterdir() if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS)
    documents: list[DocumentRecord] = []
    now = datetime.now(timezone.utc).isoformat()
    for file_path in files:
        if file_path.suffix.lower() == ".pdf":
            page_count = estimate_page_count(file_path)
            detected_type = detect_pdf_type(file_path)
            source_kind = "pdf"
        else:
            page_count = 1
            detected_type = "image"
            source_kind = "image"
        pages = [PageRecord(page_number=index + 1) for index in range(page_count)]
        documents.append(
            DocumentRecord(
                document_id=file_path.stem,
                file_name=file_path.name,
                source_path=str(file_path.resolve()),
                page_count=page_count,
                detected_type=detected_type,
                source_kind=source_kind,
                ingestion_timestamp=now,
                pages=pages,
            )
        )
    return IngestionArtifact(
        workflow_set_id=input_folder.name,
        input_folder=str(input_folder.resolve()),
        documents=documents,
    )
