FLOW_ANALYST_PROMPT = """
Explain the current workflow in plain English using only extracted evidence.
Do not invent missing links. Place ambiguities into a Needs Review section.
"""

OPPORTUNITY_FINDER_PROMPT = """
Given bottlenecks, duplicate effort, manual steps, and risk touchpoints,
propose agentic AI opportunities in three categories:
Easy + High ROI + Low Risk, Hard + High ROI + Low Risk, and High Risk.
Link each proposal to source workflow issues.
"""

RISK_REVIEWER_PROMPT = """
Critique each proposal for financial, reputational, compliance, and operational risk.
Flag ideas that should not be recommended without human approval.
"""

