"""Isolated 100% local CPU-compatible AI & document intelligence subsystem (M13)."""

from app.ai.models import (
    KNOWN_LIMITATIONS,
    MIN_CLASSES,
    MIN_TRAIN_SAMPLES,
    ModelTrainingOutcome,
    check_request_completeness,
    fallback_categorize_request,
    fallback_classify_document,
    find_similar_requests,
    predict_with_artifact,
    rank_tfidf_documents,
    suggest_priority,
    train_text_classifier,
)
from app.ai.preprocessing import (
    PdfTextExtractionResult,
    extract_document_metadata,
    extract_pdf_text,
    normalize_text,
    redact_pii_for_logs,
)
from app.ai.resource_monitor import AiResourceMonitor, ai_resource_monitor

__all__ = [
    "KNOWN_LIMITATIONS",
    "MIN_CLASSES",
    "MIN_TRAIN_SAMPLES",
    "AiResourceMonitor",
    "ModelTrainingOutcome",
    "PdfTextExtractionResult",
    "ai_resource_monitor",
    "check_request_completeness",
    "extract_document_metadata",
    "extract_pdf_text",
    "fallback_categorize_request",
    "fallback_classify_document",
    "find_similar_requests",
    "normalize_text",
    "predict_with_artifact",
    "rank_tfidf_documents",
    "redact_pii_for_logs",
    "suggest_priority",
    "train_text_classifier",
]
