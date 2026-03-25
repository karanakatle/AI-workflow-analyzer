from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SourceRef(BaseModel):
    document_id: str
    file_name: str
    source_path: str
    page_number: int | None = None
    extraction_method: str | None = None


class PageRecord(BaseModel):
    page_number: int
    page_type: str = "unknown"


class DocumentRecord(BaseModel):
    document_id: str
    file_name: str
    source_path: str
    page_count: int
    detected_type: str
    source_kind: str = "pdf"
    ingestion_timestamp: str
    pages: list[PageRecord] = Field(default_factory=list)


class IngestionArtifact(BaseModel):
    workflow_set_id: str
    input_folder: str
    documents: list[DocumentRecord]


class TextBlock(BaseModel):
    document_id: str
    page_number: int | None
    text: str
    block_type: str
    confidence: float
    extraction_method: str
    source_path: str


class LowConfidenceItem(BaseModel):
    document_id: str
    page_number: int | None
    issue_type: str
    text: str
    confidence: float
    suggested_action: str
    source_path: str


class TableRecord(BaseModel):
    document_id: str
    page_number: int | None
    title: str
    rows: list[list[str]] = Field(default_factory=list)
    confidence: float
    source_path: str


class ExtractionArtifact(BaseModel):
    text_blocks: list[TextBlock] = Field(default_factory=list)
    tables: list[TableRecord] = Field(default_factory=list)
    entities: dict[str, list[str]] = Field(default_factory=dict)
    low_confidence_items: list[LowConfidenceItem] = Field(default_factory=list)
    extraction_notes: list[str] = Field(default_factory=list)


class CanonicalStep(BaseModel):
    canonical_step: str
    variants: list[str] = Field(default_factory=list)
    sources: list[SourceRef] = Field(default_factory=list)
    confidence: float = 0.8
    first_seen_order: int = 0


class MappingRecord(BaseModel):
    original: str
    mapped_to: str
    confidence: float
    source: SourceRef


class CanonicalArtifact(BaseModel):
    canonical_entities: dict[str, list[str]] = Field(default_factory=dict)
    canonical_steps: list[CanonicalStep] = Field(default_factory=list)
    mappings: list[MappingRecord] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)


class GraphNode(BaseModel):
    id: str
    label: str
    lane: str = "Process"
    confidence: float = 0.8
    sources: list[SourceRef] = Field(default_factory=list)


class GraphEdge(BaseModel):
    source: str
    target: str
    label: str = ""
    confidence: float = 0.8
    sources: list[SourceRef] = Field(default_factory=list)


class GraphArtifact(BaseModel):
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    subflows: list[dict[str, Any]] = Field(default_factory=list)
    unresolved_links: list[str] = Field(default_factory=list)
    paths: list[list[str]] = Field(default_factory=list)
    mermaid: str = ""
    explanation: str = ""


class AnalysisArtifact(BaseModel):
    system_overview: str
    key_stages: list[str] = Field(default_factory=list)
    bottlenecks: list[str] = Field(default_factory=list)
    duplicate_activities: list[str] = Field(default_factory=list)
    manual_intervention_points: list[str] = Field(default_factory=list)
    risk_touchpoints: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    inconsistencies: list[str] = Field(default_factory=list)


class OpportunityRecord(BaseModel):
    title: str
    problem: str
    proposal: str
    agent_type: str
    category: str
    risk: str
    mitigation: list[str] = Field(default_factory=list)
    confidence: float
    assumptions: list[str] = Field(default_factory=list)
    linked_steps: list[str] = Field(default_factory=list)
    roi_driver: str
    roi_score: float
    ease_score: float
    risk_score: float
    final_weighted_score: float


class OpportunityArtifact(BaseModel):
    opportunities: list[OpportunityRecord] = Field(default_factory=list)
    review_notes: list[str] = Field(default_factory=list)
