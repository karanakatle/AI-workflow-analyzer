from __future__ import annotations

from src.models.artifacts import AnalysisArtifact, OpportunityArtifact, OpportunityRecord


def _score(roi: float, ease: float, risk: float, confidence: float, weights: dict[str, float]) -> float:
    return round(
        roi * weights["roi"] + ease * weights["ease"] + risk * weights["risk"] + confidence * weights["confidence"],
        2,
    )


def run(analysis: AnalysisArtifact, scoring: dict) -> OpportunityArtifact:
    weights = scoring["weights"]
    categories = scoring["categories"]
    opportunities: list[OpportunityRecord] = []

    if not analysis.key_stages:
        return OpportunityArtifact(
            opportunities=[],
            review_notes=[
                "No proposals were generated because the current-state workflow could not be reconstructed with enough confidence."
            ],
        )

    if analysis.manual_intervention_points:
        roi = 0.84
        ease = 0.82
        risk = 0.8
        confidence = 0.79
        opportunities.append(
            OpportunityRecord(
                title="Agent-Assisted Manual Review Triage",
                problem="Manual validation and review work appears in multiple workflow stages.",
                proposal="Use a classification and triage agent to pre-sort routine items, surface only ambiguous cases to a human, and produce evidence-backed review notes.",
                agent_type="Classification Agent",
                category=categories["easy_high_roi_low_risk"],
                risk="Low",
                mitigation=["Keep a human approval gate for low-confidence cases.", "Log all triage reasons for audit."],
                confidence=confidence,
                assumptions=["Manual review volume is material enough that partial triage will save analyst time."],
                linked_steps=analysis.manual_intervention_points[:5],
                roi_driver="Reduced analyst review effort and faster exception handling.",
                roi_score=roi,
                ease_score=ease,
                risk_score=risk,
                final_weighted_score=_score(roi, ease, risk, confidence, weights),
            )
        )

    if analysis.duplicate_activities or any("handoff" in item.lower() for item in analysis.bottlenecks):
        roi = 0.88
        ease = 0.55
        risk = 0.76
        confidence = 0.71
        opportunities.append(
            OpportunityRecord(
                title="Workflow Routing and Reconciliation Copilot",
                problem="Repeated or duplicated steps suggest handoff and reconciliation overhead across the workflow.",
                proposal="Introduce a routing and reconciliation agent that compares case context, maps it to the canonical flow, and flags duplicate processing or missing transitions.",
                agent_type="Routing/Reconciliation Agent",
                category=categories["hard_high_roi_low_risk"],
                risk="Medium",
                mitigation=["Start with recommendation-only mode.", "Require human approval before changing downstream routing."],
                confidence=confidence,
                assumptions=["Duplicate activities represent real rework rather than documentation repetition."],
                linked_steps=analysis.duplicate_activities[:5] or analysis.key_stages[:3],
                roi_driver="Lower rework and reduced cycle time across shared-core modules.",
                roi_score=roi,
                ease_score=ease,
                risk_score=risk,
                final_weighted_score=_score(roi, ease, risk, confidence, weights),
            )
        )

    if analysis.risk_touchpoints:
        roi = 0.72
        ease = 0.32
        risk = 0.24
        confidence = 0.64
        opportunities.append(
            OpportunityRecord(
                title="Autonomous Decisioning on High-Risk Financial Steps",
                problem="Some stages touch fraud, clearing, posting, or other financially sensitive decisions.",
                proposal="Use AI to make or bypass decisions directly in high-risk financial steps without mandatory human oversight.",
                agent_type="Autonomous Decision Agent",
                category=categories["high_risk"],
                risk="High",
                mitigation=["Do not recommend for pilot without strict governance.", "Keep human approval and rollback controls if explored at all."],
                confidence=confidence,
                assumptions=["Decision boundaries are well enough understood to automate.", "Downstream financial controls can absorb model errors."],
                linked_steps=analysis.risk_touchpoints[:5],
                roi_driver="Potentially large cycle-time reduction, but with outsized downside risk.",
                roi_score=roi,
                ease_score=ease,
                risk_score=risk,
                final_weighted_score=_score(roi, ease, risk, confidence, weights),
            )
        )

    opportunities.sort(key=lambda item: item.final_weighted_score, reverse=True)
    return OpportunityArtifact(
        opportunities=opportunities,
        review_notes=["Recommendations are heuristic in v1 and should be refined after reviewing low-confidence source items."],
    )
