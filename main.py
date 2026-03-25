from __future__ import annotations

import argparse
from pathlib import Path

from src.stages import analyze, extract, ingest, normalize, propose, reconstruct, report
from src.utils.io import load_yaml, timestamp_slug, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Local prototype for PDF workflow analysis.")
    parser.add_argument("--input-folder", required=True, help="Folder containing one workflow set of PDFs.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(__file__).resolve().parent
    input_folder = (root / args.input_folder).resolve() if not Path(args.input_folder).is_absolute() else Path(args.input_folder)
    settings = load_yaml(root / "config" / "settings.yaml")
    synonyms = load_yaml(root / "config" / "synonyms.yaml")
    scoring = load_yaml(root / "config" / "scoring.yaml")

    if not input_folder.exists() or not input_folder.is_dir():
        raise SystemExit(f"Input folder does not exist: {input_folder}")

    run_dir = root / settings["run_output_root"] / f"{timestamp_slug()}_{input_folder.name}"
    run_dir.mkdir(parents=True, exist_ok=True)

    ingestion_artifact = ingest.run(input_folder)
    write_json(run_dir / "01_ingestion.json", ingestion_artifact.model_dump())

    extraction_artifact = extract.run(ingestion_artifact, settings)
    write_json(run_dir / "02_extraction.json", extraction_artifact.model_dump())
    write_json(run_dir / "review_queue.json", extraction_artifact.model_dump().get("low_confidence_items", []))

    canonical_artifact = normalize.run(extraction_artifact, synonyms)
    write_json(run_dir / "03_canonical.json", canonical_artifact.model_dump())

    graph_artifact = reconstruct.run(canonical_artifact, settings["max_summary_steps"])
    write_json(run_dir / "04_graph.json", graph_artifact.model_dump())

    analysis_artifact = analyze.run(extraction_artifact, canonical_artifact, graph_artifact, settings)
    write_json(run_dir / "05_analysis.json", analysis_artifact.model_dump())

    opportunity_artifact = propose.run(analysis_artifact, scoring)
    write_json(run_dir / "06_opportunities.json", opportunity_artifact.model_dump())

    report.render(
        ingestion_artifact,
        extraction_artifact,
        canonical_artifact,
        graph_artifact,
        analysis_artifact,
        opportunity_artifact,
        run_dir,
    )

    print(f"Run completed: {run_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
