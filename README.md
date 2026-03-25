# AI Workflow Analyzer Prototype

Local-first prototype for analyzing process-flow PDFs and producing:

- structured extraction artifacts
- normalized workflow steps
- Mermaid diagrams
- current-state analysis
- agentic AI opportunity suggestions
- a business-readable Markdown report

## Run

```bash
python3 main.py --input-folder data/inputs/example_case
```

Outputs are written under `data/runs/<timestamp>_<case-name>/`.

## Current constraints

- Designed for single-user local use
- Uses no-install fallbacks where PDF/OCR libraries are unavailable
- If high-quality extraction is not possible, the pipeline surfaces low-confidence items instead of guessing
- Stronger extraction can be plugged in later without changing stage contracts

