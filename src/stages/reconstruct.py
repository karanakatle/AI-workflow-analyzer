from __future__ import annotations

from src.models.artifacts import CanonicalArtifact, GraphArtifact, GraphEdge, GraphNode
from src.utils.text import slugify


def _lane_for_step(step: str) -> str:
    lowered = step.lower()
    if "fraud" in lowered:
        return "Fraud"
    if "lockbox" in lowered:
        return "Lockbox"
    if "atm" in lowered:
        return "ATM"
    if "clear" in lowered or "cash letter" in lowered:
        return "Clearing"
    if "post" in lowered:
        return "Posting"
    return "Process"


def _to_mermaid(nodes: list[GraphNode], edges: list[GraphEdge]) -> str:
    lines = ["flowchart TD"]
    for node in nodes:
        lines.append(f"    {node.id}[{node.label}]")
    for edge in edges:
        connector = f'|{edge.label}|' if edge.label else ""
        lines.append(f"    {edge.source} -->{connector} {edge.target}")
    return "\n".join(lines)


def run(canonical: CanonicalArtifact, max_summary_steps: int) -> GraphArtifact:
    artifact = GraphArtifact()
    selected_steps = canonical.canonical_steps[:max_summary_steps]
    for step in selected_steps:
        node = GraphNode(
            id=slugify(step.canonical_step),
            label=step.canonical_step,
            lane=_lane_for_step(step.canonical_step),
            confidence=step.confidence,
            sources=step.sources,
        )
        artifact.nodes.append(node)

    for index, node in enumerate(artifact.nodes[:-1]):
        next_node = artifact.nodes[index + 1]
        artifact.edges.append(
            GraphEdge(
                source=node.id,
                target=next_node.id,
                confidence=min(node.confidence, next_node.confidence),
                sources=node.sources[:1] + next_node.sources[:1],
            )
        )

    artifact.subflows = [
        {"name": lane, "steps": [node.label for node in artifact.nodes if node.lane == lane]}
        for lane in sorted({node.lane for node in artifact.nodes})
    ]
    artifact.subflows = [subflow for subflow in artifact.subflows if subflow["steps"]]

    if any("low-confidence" in conflict.lower() for conflict in canonical.conflicts):
        artifact.unresolved_links.append("Some normalized steps have low-confidence mappings and may need manual edge review.")
    if len(artifact.nodes) < 2:
        artifact.unresolved_links.append("Insufficient extracted steps to reconstruct a reliable flow.")

    artifact.paths = [[node.label for node in artifact.nodes]] if artifact.nodes else []
    artifact.mermaid = _to_mermaid(artifact.nodes, artifact.edges)
    explanation_parts = []
    if artifact.nodes:
        explanation_parts.append(
            f"The workflow appears to start with {artifact.nodes[0].label} and move through {len(artifact.nodes)} normalized stages."
        )
    if artifact.subflows:
        explanation_parts.append(
            "Detected subflows include " + ", ".join(subflow["name"] for subflow in artifact.subflows) + "."
        )
    if artifact.unresolved_links:
        explanation_parts.append("Needs review: " + " ".join(artifact.unresolved_links))
    artifact.explanation = " ".join(explanation_parts).strip()
    return artifact

