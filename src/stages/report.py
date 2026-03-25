from __future__ import annotations

from pathlib import Path

from src.models.artifacts import AnalysisArtifact, CanonicalArtifact, ExtractionArtifact, GraphArtifact, IngestionArtifact, OpportunityArtifact


def _bullet_list(items: list[str], fallback: str = "None identified") -> str:
    if not items:
        return f"- {fallback}"
    return "\n".join(f"- {item}" for item in items)


def _status_line(analysis: AnalysisArtifact, opportunities: OpportunityArtifact) -> str:
    if not analysis.key_stages:
        return "Blocked pending extraction review"
    if not opportunities.opportunities:
        return "Current-state reconstructed, but future-state recommendations need more evidence"
    return "Current-state reconstructed and recommendation-ready"


def _roi_example(opportunities: OpportunityArtifact) -> str:
    if not opportunities.opportunities:
        return "No opportunity was scored, so no ROI dry run is available."
    top = opportunities.opportunities[0]
    return (
        f"Assume the current process spends 100 analyst hours per month on `{top.title}`-related work, "
        "with a blended cost of 50 per hour. If the proposal reduces effort by 25%, monthly savings are "
        "100 x 50 x 0.25 = 1,250. Annualized savings are approximately 15,000. "
        "This is a dry-run example only and must be replaced with actual volume and effort data."
    )


def render(
    ingestion: IngestionArtifact,
    extraction: ExtractionArtifact,
    canonical: CanonicalArtifact,
    graph: GraphArtifact,
    analysis: AnalysisArtifact,
    opportunities: OpportunityArtifact,
    output_dir: Path,
) -> str:
    report = f"""# Workflow Analysis Report

## Executive Summary

This prototype analyzed `{ingestion.workflow_set_id}` using a local-first pipeline. It reconstructed a preliminary current-state workflow, flagged ambiguity for review, and generated agentic AI opportunities intended to accelerate analyst review rather than replace business judgment.

### Manager Snapshot

- Status: {_status_line(analysis, opportunities)}
- Documents reviewed: {len(ingestion.documents)}
- Current-state workflow confidence: {"usable" if analysis.key_stages else "insufficient"}
- Recommendation readiness: {"ready" if opportunities.opportunities else "not ready until extraction issues are resolved"}

## Current State

### Source Inventory

- Workflow set: `{ingestion.workflow_set_id}`
- Documents analyzed: {len(ingestion.documents)}
- Extracted text blocks: {len(extraction.text_blocks)}
- Low-confidence items: {len(extraction.low_confidence_items)}
- Extraction notes: {len(extraction.extraction_notes)}

### Workflow Explanation

{analysis.system_overview}

### Key Stages

{_bullet_list(analysis.key_stages)}

### Mermaid Diagram

```mermaid
{graph.mermaid}
```

## Review Queue

{_bullet_list([f"{item.document_id}: {item.text[:120]} (confidence={item.confidence})" for item in extraction.low_confidence_items])}

### Extraction Notes

{_bullet_list(extraction.extraction_notes)}

## Operational Findings

### Bottlenecks

{_bullet_list(analysis.bottlenecks)}

### Duplicate Activities

{_bullet_list(analysis.duplicate_activities)}

### Manual Intervention Points

{_bullet_list(analysis.manual_intervention_points)}

### Risk / Compliance Touchpoints

{_bullet_list(analysis.risk_touchpoints)}

### Data Inconsistencies and Assumptions

{_bullet_list(analysis.inconsistencies + analysis.assumptions)}

## Agentic AI Opportunities

"""
    for index, opportunity in enumerate(opportunities.opportunities, start=1):
        report += f"""### {index}. {opportunity.title}

- Category: {opportunity.category}
- Agent type: {opportunity.agent_type}
- Problem: {opportunity.problem}
- Proposal: {opportunity.proposal}
- Risk: {opportunity.risk}
- Mitigations: {", ".join(opportunity.mitigation)}
- Linked steps: {", ".join(opportunity.linked_steps) if opportunity.linked_steps else "None"}
- Scores: ROI={opportunity.roi_score}, Ease={opportunity.ease_score}, Risk={opportunity.risk_score}, Confidence={opportunity.confidence}, Final={opportunity.final_weighted_score}
- Assumptions: {", ".join(opportunity.assumptions)}

"""

    if not opportunities.opportunities and opportunities.review_notes:
        report += _bullet_list(opportunities.review_notes) + "\n\n"

    report += """## Recommended Framing For Stakeholders

- Treat this as an analyst-assist prototype, not an autonomous decision engine.
- Validate the current-state workflow and review queue before socializing future-state AI recommendations.
- Only treat proposals as credible when the workflow reconstruction is supported by readable source evidence.

"""

    report += f"""## ROI Dry Run

{_roi_example(opportunities)}

## Sensitivity Analysis

- Best case: higher-than-expected reduction in manual work and clean workflow data increase realized savings.
- Base case: partial automation plus human review yields moderate cycle-time and effort gains.
- Worst case: unclear source flows and heavy exception volume limit benefit until workflow clarification is complete.

## Next Steps

- Review the low-confidence queue before treating the reconstructed workflow as final.
- Validate the canonical steps and Mermaid diagram with an SME or your manager.
- Replace dry-run ROI assumptions with actual volume and effort numbers from the source documents.
"""
    if opportunities.opportunities:
        report += "- Pilot the top ranked low-risk opportunity in recommendation-only mode.\n"
    else:
        report += "- Improve extraction fidelity before generating future-state recommendations.\n"
    (output_dir / "07_report.md").write_text(report, encoding="utf-8")
    (output_dir / "07_workflow.mmd").write_text(graph.mermaid, encoding="utf-8")
    return report
