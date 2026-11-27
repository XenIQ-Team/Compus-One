"""Pydantic v2 contracts for local CPU AI triage, completeness, document analysis, search, and model governance."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

HUMAN_AUTH_DISCLAIMER = (
    "AI Advisory Only — Official approval, rejection, or document issuance requires authorized human staff action."
)


class AiAdvisoryBase(BaseModel):
    advisory_only: Literal[True] = True
    human_authorization_required: Literal[True] = True
    disclaimer: str = HUMAN_AUTH_DISCLAIMER
    inference_mode: Literal["ml_model", "tfidf_similarity", "rule_fallback"]
    low_confidence: bool = False
    latency_ms: float


class AiScoreCandidate(BaseModel):
    label: str
    score: float


class SimilarRequestOut(BaseModel):
    request_id: str
    reference_code: str
    service_title: str
    status: str
    similarity_score: float


class RequestTriageOut(AiAdvisoryBase):
    request_id: str
    predicted_category: str
    confidence: float
    suggested_priority: str
    top_candidates: list[AiScoreCandidate] = Field(default_factory=list)
    similar_requests: list[SimilarRequestOut] = Field(default_factory=list)
    model_version: int | None = None
    limitations: list[str] = Field(default_factory=list)


class CompletenessCheckItem(BaseModel):
    check: str
    passed: bool
    detail: str


class RequestCompletenessOut(AiAdvisoryBase):
    request_id: str
    is_complete: bool
    completeness_score: float
    missing_fields: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    checks: list[CompletenessCheckItem] = Field(default_factory=list)


class DocumentAnalysisOut(AiAdvisoryBase):
    document_id: str
    original_filename: str
    predicted_document_type: str
    confidence: float
    top_candidates: list[AiScoreCandidate] = Field(default_factory=list)
    extracted_metadata: dict[str, object] = Field(default_factory=dict)
    text_excerpt: str = ""
    page_count: int | None = None
    char_count: int = 0
    word_count: int = 0
    needs_ocr: bool = False
    model_version: int | None = None
    limitations: list[str] = Field(default_factory=list)


class AiSearchHitOut(BaseModel):
    entity_type: str
    entity_id: str
    title: str
    category: str
    score: float
    snippet: str


class AiSearchResponse(BaseModel):
    query: str
    total: int
    latency_ms: float
    advisory_only: Literal[True] = True
    hits: list[AiSearchHitOut] = Field(default_factory=list)


class PolicyDocumentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    category: str = Field(default="Academic Policy", min_length=2, max_length=64)
    content_text: str = Field(min_length=10, max_length=20000)
    is_active: bool = True


class PolicyDocumentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    category: str | None = Field(default=None, min_length=2, max_length=64)
    content_text: str | None = Field(default=None, min_length=10, max_length=20000)
    is_active: bool | None = None


class PolicyDocumentOut(BaseModel):
    id: str
    title: str
    category: str
    content_text: str
    is_active: bool
    created_by_id: str | None = None
    created_at: datetime
    updated_at: datetime


class AiModelRunOut(BaseModel):
    id: str
    model_name: str
    version: int
    algorithm: str
    status: str
    sample_count: int
    class_count: int
    metrics: dict[str, object] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)
    artifact_sha256: str | None = None
    is_active: bool
    created_at: datetime


class AiRetrainRequest(BaseModel):
    models: list[str] | None = None


class AiRetrainResponse(BaseModel):
    runs: list[AiModelRunOut] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class AiResourceSnapshotOut(BaseModel):
    process_rss_mb: float
    system_ram_available_mb: float
    cpu_logical_cores: int
    process_cpu_percent: float
    models_disk_kb: float
    within_memory_budget: bool
    total_inferences: int
    fallback_inferences: int
    failed_inferences: int
    avg_latency_ms: float


class AiStatusOut(BaseModel):
    enabled: bool
    auto_decision_prohibited: bool
    min_confidence_threshold: float
    max_memory_mb: int
    active_models: list[AiModelRunOut] = Field(default_factory=list)
    resources: AiResourceSnapshotOut
    known_limitations: list[str] = Field(default_factory=list)
