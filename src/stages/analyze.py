from __future__ import annotations

from src.models.artifacts import AnalysisArtifact, CanonicalArtifact, ExtractionArtifact, GraphArtifact


def run(extraction: ExtractionArtifact, canonical: CanonicalArtifact, graph: GraphArtifact, settings: dict) -> AnalysisArtifact:
    manual_keywords = [keyword.lower() for keyword in settings.get("manual_keywords", [])]
    risk_keywords = [keyword.lower() for keyword in settings.get("risk_keywords", [])]

    manual_steps: list[str] = []
    risk_steps: list[str] = []
    duplicates: list[str] = []
    seen = set()
    for step in canonical.canonical_steps:
        lowered = step.canonical_step.lower()
        if any(keyword in lowered for keyword in manual_keywords):
            manual_steps.append(step.canonical_step)
        if any(keyword in lowered for keyword in risk_keywords):
            risk_steps.append(step.canonical_step)
        if step.canonical_step in seen:
            duplicates.append(step.canonical_step)
        seen.add(step.canonical_step)

    bottlenecks = []
    if manual_steps:
        bottlenecks.append("Manual review and validation steps appear repeatedly and likely create operational delay.")
    if extraction.low_confidence_items:
        bottlenecks.append("Source-document ambiguity may hide undocumented work or unclear handoffs.")
    if extraction.tables:
        bottlenecks.append("Volume or effort table data is present and should be compared against the flow for hidden bottlenecks.")

    overview = graph.explanation or "The prototype reconstructed a preliminary current-state workflow from available PDF evidence."
    key_stages = [node.label for node in graph.nodes[:8]]
    assumptions = list(canonical.assumptions)
    assumptions.append("Where source extraction quality was limited, the prototype preferred marking ambiguity over guessing.")

    return AnalysisArtifact(
        system_overview=overview,
        key_stages=key_stages,
        bottlenecks=bottlenecks,
        duplicate_activities=sorted(set(duplicates)),
        manual_intervention_points=sorted(set(manual_steps)),
        risk_touchpoints=sorted(set(risk_steps)),
        assumptions=assumptions,
        inconsistencies=canonical.conflicts + graph.unresolved_links,
    )

