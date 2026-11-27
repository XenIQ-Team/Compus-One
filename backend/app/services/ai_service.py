"""Orchestration service for local CPU AI triage, completeness checks, document analysis, search, and policies."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.models import (
    KNOWN_LIMITATIONS,
    fallback_categorize_request,
    fallback_classify_document,
    find_similar_requests,
    predict_with_artifact,
    rank_tfidf_documents,
    suggest_priority,
    train_text_classifier,
)
from app.ai.models import (
    check_request_completeness as evaluate_completeness_rules,
)
from app.ai.preprocessing import (
    extract_document_metadata,
    extract_pdf_text,
    normalize_text,
    redact_pii_for_logs,
)
from app.ai.resource_monitor import ai_resource_monitor
from app.core.config import Settings
from app.core.errors import AppError, ForbiddenError, NotFoundError, ValidationAppError
from app.db.models.academics import Enrollment, TeacherAssignment
from app.db.models.ai import AiModelRun, AiPrediction, PolicyDocument
from app.db.models.comms import Announcement
from app.db.models.paperwork import (
    AdministrativeRequest,
    AdministrativeService,
    Document,
    DocumentTemplate,
)
from app.db.models.system import SystemSetting
from app.schemas.ai import (
    AiModelRunOut,
    AiResourceSnapshotOut,
    AiRetrainResponse,
    AiScoreCandidate,
    AiSearchHitOut,
    AiSearchResponse,
    AiStatusOut,
    CompletenessCheckItem,
    DocumentAnalysisOut,
    PolicyDocumentCreate,
    PolicyDocumentOut,
    PolicyDocumentUpdate,
    RequestCompletenessOut,
    RequestTriageOut,
    SimilarRequestOut,
)
from app.security.audit import record_audit_event
from app.security.dependencies import AuthContext
from app.services import document_service

logger = logging.getLogger("campusone.ai")

InferenceMode = Literal["ml_model", "tfidf_similarity", "rule_fallback"]


def _read_setting_json(db: Session, key: str, default: Any) -> Any:
    row = db.get(SystemSetting, key)
    if row is None:
        return default
    try:
        return json.loads(row.value_json)
    except ValueError:
        return default


def _is_ai_enabled(db: Session) -> bool:
    raw = _read_setting_json(db, "ai.enabled", True)
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        return raw.strip().lower() in {"1", "true", "yes", "on"}
    return bool(raw)


def _assert_ai_enabled(db: Session) -> None:
    if not _is_ai_enabled(db):
        raise AppError(
            "AI_DISABLED",
            "Local AI engine is disabled by institutional policy (system setting ai.enabled=false).",
            status_code=503,
        )


def _min_confidence(db: Session) -> float:
    raw = _read_setting_json(db, "ai.min_confidence_threshold", 0.55)
    try:
        return max(0.05, min(0.99, float(raw)))
    except (TypeError, ValueError):
        return 0.55


def _max_memory_mb(db: Session) -> int:
    raw = _read_setting_json(db, "ai.max_memory_mb", 1024)
    try:
        return max(128, min(32768, int(raw)))
    except (TypeError, ValueError):
        return 1024


def _auto_decision_prohibited(db: Session) -> bool:
    return bool(_read_setting_json(db, "ai.auto_decision_prohibited", True))


def _assert_request_access(db: Session, auth: AuthContext, req: AdministrativeRequest) -> None:
    if auth.role_slug in {"admin", "super_admin"}:
        return
    if auth.role_slug == "student" and req.student_id == auth.user.id:
        return
    if auth.role_slug == "teacher":
        if req.assigned_teacher_id == auth.user.id:
            return
        if req.course_id is not None:
            assigned = set(
                db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)).all()
            )
            if req.course_id in assigned:
                return
    raise ForbiddenError("You are not authorized to access AI assistance for this request.")


def _model_run_to_out(row: AiModelRun) -> AiModelRunOut:
    try:
        metrics = json.loads(row.metrics_json or "{}")
    except ValueError:
        metrics = {}
    try:
        limitations = json.loads(row.limitations_json or "[]")
    except ValueError:
        limitations = []
    return AiModelRunOut(
        id=row.id,
        model_name=row.model_name,
        version=row.version,
        algorithm=row.algorithm,
        status=row.status,
        sample_count=row.sample_count,
        class_count=row.class_count,
        metrics=metrics if isinstance(metrics, dict) else {},
        limitations=[str(x) for x in limitations] if isinstance(limitations, list) else [],
        artifact_sha256=row.artifact_sha256,
        is_active=row.is_active,
        created_at=row.created_at,
    )


def _policy_to_out(row: PolicyDocument) -> PolicyDocumentOut:
    return PolicyDocumentOut(
        id=row.id,
        title=row.title,
        category=row.category,
        content_text=row.content_text,
        is_active=row.is_active,
        created_by_id=row.created_by_id,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _load_verified_active_run(db: Session, *, model_name: str, settings: Settings) -> tuple[AiModelRun | None, Path | None]:
    run = db.scalar(
        select(AiModelRun)
        .where(AiModelRun.model_name == model_name, AiModelRun.is_active.is_(True), AiModelRun.status == "ready")
        .order_by(AiModelRun.created_at.desc())
    )
    if run is None or not run.artifact_path:
        return None, None
    path = Path(run.artifact_path).resolve()
    models_root = settings.resolved_models_dir.resolve()
    if path.parent != models_root or not path.exists():
        logger.warning("Active AI model artifact missing or outside models_dir for %s", model_name)
        return None, None
    actual_sha = hashlib.sha256(path.read_bytes()).hexdigest()
    if run.artifact_sha256 and actual_sha != run.artifact_sha256:
        logger.warning("SHA-256 verification failed for AI artifact %s; falling back safely", path.name)
        return None, None
    return run, path


def get_ai_status(db: Session, *, settings: Settings) -> AiStatusOut:
    """Return AI configuration, active scikit-learn models, CPU/RAM snapshot, and known limitations."""
    active_runs = db.scalars(
        select(AiModelRun).where(AiModelRun.is_active.is_(True)).order_by(AiModelRun.model_name, AiModelRun.version.desc())
    ).all()
    max_mem = _max_memory_mb(db)
    snap = ai_resource_monitor.snapshot(models_dir=settings.resolved_models_dir, max_memory_mb=max_mem)
    return AiStatusOut(
        enabled=_is_ai_enabled(db),
        auto_decision_prohibited=_auto_decision_prohibited(db),
        min_confidence_threshold=_min_confidence(db),
        max_memory_mb=max_mem,
        active_models=[_model_run_to_out(r) for r in active_runs],
        resources=AiResourceSnapshotOut(**snap),
        known_limitations=list(KNOWN_LIMITATIONS),
    )


def list_model_runs(db: Session) -> list[AiModelRunOut]:
    rows = db.scalars(select(AiModelRun).order_by(AiModelRun.created_at.desc())).all()
    return [_model_run_to_out(r) for r in rows]


def _next_model_version(db: Session, model_name: str) -> int:
    current = db.scalar(select(func.max(AiModelRun.version)).where(AiModelRun.model_name == model_name))
    return int(current or 0) + 1


def retrain_models(
    db: Session,
    *,
    models: list[str] | None,
    auth: AuthContext,
    settings: Settings,
) -> AiRetrainResponse:
    """Train local CPU scikit-learn models from persisted requests & vault PDFs without fabricated metrics."""
    _assert_ai_enabled(db)
    settings.ensure_directories()

    requested = set(models) if models else {"request_categorizer", "document_classifier"}
    valid_targets = {"request_categorizer", "document_classifier"}
    unknown = requested - valid_targets
    if unknown:
        raise ValidationAppError(f"Unsupported AI model name(s): {', '.join(sorted(unknown))}")

    created_runs: list[AiModelRunOut] = []
    combined_limitations: list[str] = []

    if "request_categorizer" in requested:
        req_rows = db.execute(
            select(AdministrativeRequest, AdministrativeService)
            .join(AdministrativeService, AdministrativeService.id == AdministrativeRequest.service_id)
        ).all()
        texts: list[str] = []
        labels: list[str] = []
        for req, svc in req_rows:
            try:
                payload = json.loads(req.payload_json or "{}")
            except ValueError:
                payload = {}
            payload_text = " ".join(f"{k} {v}" for k, v in payload.items()) if isinstance(payload, dict) else ""
            # Use request payload text + priority + service title/description as features; target = svc.category
            sample_text = normalize_text(f"{req.priority} {svc.title} {svc.description} {payload_text}")
            if sample_text:
                texts.append(sample_text)
                labels.append(svc.category)

        ver = _next_model_version(db, "request_categorizer")
        artifact_path = settings.resolved_models_dir / f"request_categorizer_v{ver}.joblib"
        outcome = train_text_classifier(texts, labels, model_name="request_categorizer", artifact_path=artifact_path)

        if outcome.status == "ready":
            for prev in db.scalars(
                select(AiModelRun).where(AiModelRun.model_name == "request_categorizer", AiModelRun.is_active.is_(True))
            ).all():
                prev.is_active = False

        run_row = AiModelRun(
            model_name="request_categorizer",
            version=ver,
            algorithm=outcome.algorithm,
            status=outcome.status,
            sample_count=outcome.sample_count,
            class_count=outcome.class_count,
            metrics_json=json.dumps(outcome.metrics),
            limitations_json=json.dumps(outcome.limitations),
            artifact_path=outcome.artifact_path,
            artifact_sha256=outcome.artifact_sha256,
            is_active=(outcome.status == "ready"),
            trained_by_id=auth.user.id,
        )
        db.add(run_row)
        db.flush()
        created_runs.append(_model_run_to_out(run_row))
        combined_limitations.extend(outcome.limitations)

    if "document_classifier" in requested:
        doc_rows = db.scalars(select(Document)).all()
        req_map = {r.id: r for r in db.scalars(select(AdministrativeRequest)).all()}
        svc_map = {s.id: s for s in db.scalars(select(AdministrativeService)).all()}

        doc_texts: list[str] = []
        doc_labels: list[str] = []
        for doc in doc_rows:
            try:
                file_path = document_service._safe_vault_path(settings, doc.storage_key)
            except ValidationAppError:
                continue
            if not file_path.exists():
                continue

            extracted_text = ""
            if doc.mime_type == "application/pdf":
                try:
                    ext_res = extract_pdf_text(file_path, max_pages=10)
                    extracted_text = ext_res.normalized_text
                except Exception:
                    extracted_text = ""
            feature_text = normalize_text(f"{doc.original_filename} {extracted_text}")
            if not feature_text:
                continue

            if doc.kind == "attachment":
                label = "supporting_attachment"
            elif doc.request_id and doc.request_id in req_map:
                doc_svc = svc_map.get(req_map[doc.request_id].service_id)
                label = doc_svc.category if doc_svc else "official_pdf"
            else:
                label = "official_pdf"

            doc_texts.append(feature_text)
            doc_labels.append(label)

        ver = _next_model_version(db, "document_classifier")
        artifact_path = settings.resolved_models_dir / f"document_classifier_v{ver}.joblib"
        outcome = train_text_classifier(doc_texts, doc_labels, model_name="document_classifier", artifact_path=artifact_path)

        if outcome.status == "ready":
            for prev in db.scalars(
                select(AiModelRun).where(AiModelRun.model_name == "document_classifier", AiModelRun.is_active.is_(True))
            ).all():
                prev.is_active = False

        run_row = AiModelRun(
            model_name="document_classifier",
            version=ver,
            algorithm=outcome.algorithm,
            status=outcome.status,
            sample_count=outcome.sample_count,
            class_count=outcome.class_count,
            metrics_json=json.dumps(outcome.metrics),
            limitations_json=json.dumps(outcome.limitations),
            artifact_path=outcome.artifact_path,
            artifact_sha256=outcome.artifact_sha256,
            is_active=(outcome.status == "ready"),
            trained_by_id=auth.user.id,
        )
        db.add(run_row)
        db.flush()
        created_runs.append(_model_run_to_out(run_row))
        combined_limitations.extend(outcome.limitations)

    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="ai.models_retrained",
        resource_type="system",
        resource_id="ai_models",
        ip_address=auth.ip_address,
        metadata={
            "models": sorted(requested),
            "outcomes": [{"model": r.model_name, "version": r.version, "status": r.status} for r in created_runs],
        },
    )
    db.commit()
    return AiRetrainResponse(runs=created_runs, limitations=combined_limitations)


def activate_model_run(
    db: Session,
    *,
    run_id: str,
    auth: AuthContext,
    settings: Settings,
) -> AiModelRunOut:
    """Activate a validated ready local AI model run for its model family."""
    run = db.get(AiModelRun, run_id)
    if run is None:
        raise NotFoundError("AI model run not found.")
    if run.status != "ready" or not run.artifact_path:
        raise ValidationAppError("Only model runs with status 'ready' and a saved artifact can be activated.")

    path = Path(run.artifact_path).resolve()
    models_root = settings.resolved_models_dir.resolve()
    if path.parent != models_root or not path.exists():
        raise NotFoundError("Model artifact binary is missing from local models store.")

    actual_sha = hashlib.sha256(path.read_bytes()).hexdigest()
    if run.artifact_sha256 and actual_sha != run.artifact_sha256:
        raise ValidationAppError("Model artifact SHA-256 verification failed; refusing activation.")

    for prev in db.scalars(
        select(AiModelRun).where(AiModelRun.model_name == run.model_name, AiModelRun.is_active.is_(True))
    ).all():
        prev.is_active = False
    run.is_active = True

    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="ai.model_activated",
        resource_type="ai_model_run",
        resource_id=run.id,
        ip_address=auth.ip_address,
        metadata={"model_name": run.model_name, "version": run.version},
    )
    db.commit()
    db.refresh(run)
    return _model_run_to_out(run)


def triage_request(
    db: Session,
    *,
    request_id: str,
    auth: AuthContext,
    settings: Settings,
) -> RequestTriageOut:
    """Provide advisory category, priority cue, and duplicate similarity triage (never mutates status)."""
    _assert_ai_enabled(db)
    t0 = time.perf_counter()

    req = db.get(AdministrativeRequest, request_id)
    if req is None:
        raise NotFoundError("Administrative request not found.")
    _assert_request_access(db, auth, req)

    svc = db.get(AdministrativeService, req.service_id)
    try:
        payload_dict = json.loads(req.payload_json or "{}")
    except ValueError:
        payload_dict = {}
    payload_text = " ".join(f"{k} {v}" for k, v in payload_dict.items()) if isinstance(payload_dict, dict) else ""

    att_texts: list[str] = []
    docs = db.scalars(select(Document).where(Document.request_id == req.id)).all()
    for d in docs:
        if d.mime_type == "application/pdf":
            try:
                p = document_service._safe_vault_path(settings, d.storage_key)
                if p.exists():
                    att_texts.append(extract_pdf_text(p, max_pages=5).normalized_text[:1000])
            except Exception as exc:
                logger.warning("Skipping attachment text extraction (%s): %s", d.id, redact_pii_for_logs(str(exc)))

    combined_text = normalize_text(
        f"{svc.title if svc else ''} {svc.description if svc else ''} {payload_text} {' '.join(att_texts)}"
    )

    active_run, artifact_path = _load_verified_active_run(db, model_name="request_categorizer", settings=settings)
    limitations: list[str] = []
    mode: InferenceMode = "rule_fallback"
    top_candidates: list[tuple[str, float]] = []
    predicted_label = svc.category if svc else "General"
    confidence = 0.0
    model_version: int | None = None

    if active_run is not None and artifact_path is not None:
        try:
            predicted_label, confidence, top_candidates = predict_with_artifact(artifact_path, combined_text)
            mode = "ml_model"
            model_version = active_run.version
        except Exception as exc:
            logger.warning("ML inference fallback triggered: %s", redact_pii_for_logs(str(exc)))
            limitations.append("Active ML classifier failed cleanly at runtime; TF-IDF/rule fallback used.")

    if mode != "ml_model":
        all_svcs = db.scalars(select(AdministrativeService).where(AdministrativeService.is_active.is_(True))).all()
        svc_catalog = [
            {"category": s.category, "title": s.title, "description": s.description}
            for s in all_svcs
        ]
        predicted_label, confidence, top_candidates, raw_mode = fallback_categorize_request(combined_text, svc_catalog)
        mode = "tfidf_similarity" if raw_mode == "tfidf_similarity" else "rule_fallback"
        if active_run is None:
            limitations.append(
                "No trained 'request_categorizer' ML model is active; prediction used local TF-IDF/rule fallback."
            )

    # RBAC-scoped similar request lookup
    other_stmt = select(AdministrativeRequest).where(AdministrativeRequest.id != req.id)
    if auth.role_slug == "teacher":
        assigned = set(
            db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)).all()
        )
        other_rows = [
            r
            for r in db.scalars(other_stmt.order_by(AdministrativeRequest.submitted_at.desc()).limit(100)).all()
            if r.assigned_teacher_id == auth.user.id or (r.course_id is not None and r.course_id in assigned)
        ]
    else:
        other_rows = list(db.scalars(other_stmt.order_by(AdministrativeRequest.submitted_at.desc()).limit(100)).all())

    svc_titles = {s.id: s.title for s in db.scalars(select(AdministrativeService)).all()}
    cand_corpus = []
    for other in other_rows:
        try:
            op = json.loads(other.payload_json or "{}")
        except ValueError:
            op = {}
        op_txt = " ".join(f"{k} {v}" for k, v in op.items()) if isinstance(op, dict) else ""
        st = svc_titles.get(other.service_id, "")
        cand_corpus.append(
            {
                "request_id": other.id,
                "reference_code": other.reference_code,
                "service_title": st,
                "status": other.status,
                "text": f"{st} {op_txt}",
            }
        )

    similarity_query = normalize_text(f"{svc.title if svc else ''} {payload_text}")
    similar_raw = find_similar_requests(similarity_query, cand_corpus, threshold=0.18, top_k=5)
    similar_out = [SimilarRequestOut(**item) for item in similar_raw]
    suggested_prio = suggest_priority(payload_text, current_priority=req.priority)

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    threshold = _min_confidence(db)
    low_conf = confidence < threshold
    if low_conf:
        limitations.append(f"Confidence ({confidence:.2f}) is below configured threshold ({threshold:.2f}).")

    ai_resource_monitor.record_inference(task_type="request_triage", inference_mode=mode, latency_ms=latency_ms)

    db.add(
        AiPrediction(
            task_type="request_triage",
            request_id=req.id,
            model_run_id=active_run.id if mode == "ml_model" and active_run else None,
            inference_mode=mode,
            predicted_label=predicted_label,
            confidence=confidence,
            advisory_only=True,
            details_json=json.dumps({"suggested_priority": suggested_prio, "similar_count": len(similar_out)}),
            latency_ms=latency_ms,
            actor_id=auth.user.id,
        )
    )
    db.commit()

    return RequestTriageOut(
        request_id=req.id,
        predicted_category=predicted_label,
        confidence=round(confidence, 4),
        suggested_priority=suggested_prio,
        top_candidates=[AiScoreCandidate(label=lbl, score=sc) for lbl, sc in top_candidates],
        similar_requests=similar_out,
        model_version=model_version,
        limitations=limitations,
        inference_mode=mode,
        low_confidence=low_conf,
        latency_ms=latency_ms,
    )


def check_request_completeness(
    db: Session,
    *,
    request_id: str,
    auth: AuthContext,
    settings: Settings,
) -> RequestCompletenessOut:
    """Verify template field completeness, endorsement linkage, and attachment PDF legibility."""
    _assert_ai_enabled(db)
    t0 = time.perf_counter()

    req = db.get(AdministrativeRequest, request_id)
    if req is None:
        raise NotFoundError("Administrative request not found.")
    _assert_request_access(db, auth, req)

    svc = db.get(AdministrativeService, req.service_id)
    tpl = db.get(DocumentTemplate, svc.template_id) if svc else None

    try:
        payload_dict = json.loads(req.payload_json or "{}")
    except ValueError:
        payload_dict = {}
    if not isinstance(payload_dict, dict):
        payload_dict = {}

    try:
        form_schema = json.loads(tpl.form_schema_json or "{}") if tpl else {}
    except ValueError:
        form_schema = {}
    if not isinstance(form_schema, dict):
        form_schema = {}

    att_docs = db.scalars(
        select(Document).where(Document.request_id == req.id, Document.kind == "attachment")
    ).all()
    att_infos: list[dict[str, Any]] = []
    for d in att_docs:
        needs_ocr = False
        if d.mime_type == "application/pdf":
            try:
                p = document_service._safe_vault_path(settings, d.storage_key)
                if p.exists():
                    needs_ocr = extract_pdf_text(p, max_pages=5).needs_ocr
            except Exception:
                needs_ocr = True
        else:
            needs_ocr = True
        att_infos.append({"filename": d.original_filename, "mime_type": d.mime_type, "needs_ocr": needs_ocr})

    res = evaluate_completeness_rules(
        payload_dict,
        form_schema,
        att_infos,
        requires_teacher_endorsement=bool(svc.requires_teacher_endorsement) if svc else False,
        course_id=req.course_id,
    )
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    ai_resource_monitor.record_inference(
        task_type="request_completeness",
        inference_mode="rule_fallback",
        latency_ms=latency_ms,
    )

    label = "complete" if res["is_complete"] else "incomplete"
    db.add(
        AiPrediction(
            task_type="request_completeness",
            request_id=req.id,
            model_run_id=None,
            inference_mode="rule_fallback",
            predicted_label=label,
            confidence=float(res["completeness_score"]),
            advisory_only=True,
            details_json=json.dumps({"missing_fields": res["missing_fields"]}),
            latency_ms=latency_ms,
            actor_id=auth.user.id,
        )
    )
    db.commit()

    return RequestCompletenessOut(
        request_id=req.id,
        is_complete=bool(res["is_complete"]),
        completeness_score=float(res["completeness_score"]),
        missing_fields=[str(x) for x in res["missing_fields"]],
        warnings=[str(w) for w in res["warnings"]],
        checks=[CompletenessCheckItem(**item) for item in res["checks"]],
        inference_mode="rule_fallback",
        low_confidence=False,
        latency_ms=latency_ms,
    )


def analyze_document(
    db: Session,
    *,
    document_id: str,
    auth: AuthContext,
    settings: Settings,
) -> DocumentAnalysisOut:
    """Extract PDF text & structured metadata locally (PyMuPDF) and run advisory document classification."""
    _assert_ai_enabled(db)
    t0 = time.perf_counter()

    doc = document_service._resolve_authorized_document(db, document_id=document_id, auth=auth)
    file_path = document_service._safe_vault_path(settings, doc.storage_key)
    if not file_path.exists():
        raise NotFoundError("Document binary is missing from storage vault.")

    limitations: list[str] = []
    raw_text = ""
    norm_text = ""
    page_count: int | None = None
    char_count = 0
    word_count = 0
    needs_ocr = False
    pdf_meta: dict[str, str] = {}

    if doc.mime_type == "application/pdf":
        try:
            ext = extract_pdf_text(file_path, max_pages=30)
            raw_text = ext.raw_text
            norm_text = ext.normalized_text
            page_count = ext.page_count
            char_count = ext.char_count
            word_count = ext.word_count
            needs_ocr = ext.needs_ocr
            pdf_meta = ext.pdf_metadata
            if needs_ocr:
                limitations.append(
                    "PDF pages contain minimal or zero embedded text (possible scan/image PDF). "
                    "Local OCR is not bundled; classification relies on filename and metadata."
                )
        except Exception as exc:
            logger.warning("PyMuPDF text extraction failed for doc %s: %s", doc.id, redact_pii_for_logs(str(exc)))
            limitations.append("PDF text extraction encountered an error; falling back to filename heuristics.")
    else:
        needs_ocr = True
        page_count = 1
        limitations.append("Image attachment has no text layer; OCR is not enabled on local CPU host.")

    extracted_meta = extract_document_metadata(raw_text, pdf_meta)
    feature_text = normalize_text(f"{doc.original_filename} {norm_text}")

    active_run, artifact_path = _load_verified_active_run(db, model_name="document_classifier", settings=settings)
    mode: InferenceMode = "rule_fallback"
    predicted_label = "general_document"
    confidence = 0.0
    top_candidates: list[tuple[str, float]] = []
    model_version: int | None = None

    if active_run is not None and artifact_path is not None and feature_text:
        try:
            predicted_label, confidence, top_candidates = predict_with_artifact(artifact_path, feature_text)
            mode = "ml_model"
            model_version = active_run.version
        except Exception as exc:
            logger.warning("Document classifier artifact fallback: %s", redact_pii_for_logs(str(exc)))
            limitations.append("Trained document classifier failed safely; rule fallback used.")

    if mode != "ml_model":
        predicted_label, confidence, top_candidates, _ = fallback_classify_document(
            norm_text, doc.original_filename
        )
        mode = "rule_fallback"
        if active_run is None:
            limitations.append("No trained 'document_classifier' model active; used deterministic keyword classifier.")

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    threshold = _min_confidence(db)
    low_conf = confidence < threshold
    if low_conf:
        limitations.append(f"Confidence ({confidence:.2f}) is below configured threshold ({threshold:.2f}).")

    ai_resource_monitor.record_inference(task_type="document_analysis", inference_mode=mode, latency_ms=latency_ms)

    db.add(
        AiPrediction(
            task_type="document_analysis",
            request_id=doc.request_id,
            document_id=doc.id,
            model_run_id=active_run.id if mode == "ml_model" and active_run else None,
            inference_mode=mode,
            predicted_label=predicted_label,
            confidence=confidence,
            advisory_only=True,
            details_json=json.dumps({"needs_ocr": needs_ocr, "word_count": word_count}),
            latency_ms=latency_ms,
            actor_id=auth.user.id,
        )
    )
    db.commit()

    excerpt = norm_text[:360] + ("..." if len(norm_text) > 360 else "")
    return DocumentAnalysisOut(
        document_id=doc.id,
        original_filename=doc.original_filename,
        predicted_document_type=predicted_label,
        confidence=round(confidence, 4),
        top_candidates=[AiScoreCandidate(label=lbl, score=sc) for lbl, sc in top_candidates],
        extracted_metadata=extracted_meta,
        text_excerpt=excerpt,
        page_count=page_count,
        char_count=char_count,
        word_count=word_count,
        needs_ocr=needs_ocr,
        model_version=model_version,
        limitations=limitations,
        inference_mode=mode,
        low_confidence=low_conf,
        latency_ms=latency_ms,
    )


def intelligent_search(
    db: Session,
    *,
    query: str,
    limit: int,
    auth: AuthContext,
    settings: Settings,
) -> AiSearchResponse:
    """RBAC-filtered local TF-IDF cosine ranking across policies, services, announcements, and scoped requests."""
    _assert_ai_enabled(db)
    t0 = time.perf_counter()

    corpus: list[dict[str, Any]] = []

    for pol in db.scalars(select(PolicyDocument).where(PolicyDocument.is_active.is_(True))).all():
        corpus.append(
            {
                "entity_type": "policy",
                "entity_id": pol.id,
                "title": pol.title,
                "category": pol.category,
                "text": pol.content_text,
            }
        )

    for svc in db.scalars(select(AdministrativeService).where(AdministrativeService.is_active.is_(True))).all():
        corpus.append(
            {
                "entity_type": "service",
                "entity_id": svc.id,
                "title": f"{svc.code} — {svc.title}",
                "category": svc.category,
                "text": f"{svc.title} {svc.description} SLA {svc.sla_hours} hours",
            }
        )

    # Scoped announcements
    enrolled_courses = set()
    if auth.role_slug == "student":
        enrolled_courses = set(
            db.scalars(select(Enrollment.course_id).where(Enrollment.student_id == auth.user.id)).all()
        )
    elif auth.role_slug == "teacher":
        enrolled_courses = set(
            db.scalars(select(TeacherAssignment.course_id).where(TeacherAssignment.teacher_id == auth.user.id)).all()
        )

    for ann in db.scalars(select(Announcement).order_by(Announcement.published_at.desc()).limit(60)).all():
        visible = (
            auth.role_slug in {"admin", "super_admin"}
            or ann.scope_type == "campus"
            or (ann.scope_type == "role" and ann.scope_target_id == auth.role_slug)
            or (ann.scope_type == "course" and ann.scope_target_id in enrolled_courses)
        )
        if visible:
            corpus.append(
                {
                    "entity_type": "announcement",
                    "entity_id": ann.id,
                    "title": ann.title,
                    "category": f"Announcement ({ann.scope_type})",
                    "text": ann.body,
                }
            )

    # Strictly RBAC-scoped requests
    req_stmt = select(AdministrativeRequest).order_by(AdministrativeRequest.submitted_at.desc()).limit(80)
    svc_map = {s.id: s for s in db.scalars(select(AdministrativeService)).all()}
    for req in db.scalars(req_stmt).all():
        allowed = (
            auth.role_slug in {"admin", "super_admin"}
            or (auth.role_slug == "student" and req.student_id == auth.user.id)
            or (
                auth.role_slug == "teacher"
                and (req.assigned_teacher_id == auth.user.id or (req.course_id in enrolled_courses))
            )
        )
        if not allowed:
            continue
        req_svc = svc_map.get(req.service_id)
        try:
            p = json.loads(req.payload_json or "{}")
            p_txt = " ".join(f"{k} {v}" for k, v in p.items()) if isinstance(p, dict) else ""
        except ValueError:
            p_txt = ""
        corpus.append(
            {
                "entity_type": "request",
                "entity_id": req.id,
                "title": f"{req.reference_code} — {req_svc.title if req_svc else 'Request'}",
                "category": f"Request ({req.status})",
                "text": f"{req.reference_code} {req.status} {p_txt}",
            }
        )

    ranked = rank_tfidf_documents(query, corpus, top_k=limit)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    ai_resource_monitor.record_inference(
        task_type="intelligent_search",
        inference_mode="tfidf_similarity",
        latency_ms=latency_ms,
    )
    _ = settings  # reserved for future local index persistence
    hits = [
        AiSearchHitOut(
            entity_type=str(item["entity_type"]),
            entity_id=str(item["entity_id"]),
            title=str(item["title"]),
            category=str(item["category"]),
            score=float(item["score"]),
            snippet=str(item["snippet"]),
        )
        for item in ranked
    ]
    return AiSearchResponse(query=query.strip(), total=len(hits), latency_ms=latency_ms, hits=hits)


def list_policies(db: Session, *, auth: AuthContext) -> list[PolicyDocumentOut]:
    stmt = select(PolicyDocument).order_by(PolicyDocument.updated_at.desc())
    if auth.role_slug not in {"admin", "super_admin"}:
        stmt = stmt.where(PolicyDocument.is_active.is_(True))
    return [_policy_to_out(row) for row in db.scalars(stmt).all()]


def create_policy(db: Session, *, payload: PolicyDocumentCreate, auth: AuthContext) -> PolicyDocumentOut:
    row = PolicyDocument(
        title=payload.title.strip(),
        category=payload.category.strip(),
        content_text=payload.content_text.strip(),
        is_active=payload.is_active,
        created_by_id=auth.user.id,
    )
    db.add(row)
    db.flush()
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="ai.policy_created",
        resource_type="policy_document",
        resource_id=row.id,
        ip_address=auth.ip_address,
        metadata={"title": row.title, "category": row.category},
    )
    db.commit()
    db.refresh(row)
    return _policy_to_out(row)


def update_policy(
    db: Session,
    *,
    policy_id: str,
    payload: PolicyDocumentUpdate,
    auth: AuthContext,
) -> PolicyDocumentOut:
    row = db.get(PolicyDocument, policy_id)
    if row is None:
        raise NotFoundError("Policy document not found.")
    if payload.title is not None:
        row.title = payload.title.strip()
    if payload.category is not None:
        row.category = payload.category.strip()
    if payload.content_text is not None:
        row.content_text = payload.content_text.strip()
    if payload.is_active is not None:
        row.is_active = payload.is_active

    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="ai.policy_updated",
        resource_type="policy_document",
        resource_id=row.id,
        ip_address=auth.ip_address,
        metadata={"title": row.title, "is_active": row.is_active},
    )
    db.commit()
    db.refresh(row)
    return _policy_to_out(row)


def delete_policy(db: Session, *, policy_id: str, auth: AuthContext) -> None:
    row = db.get(PolicyDocument, policy_id)
    if row is None:
        raise NotFoundError("Policy document not found.")
    title = row.title
    db.delete(row)
    record_audit_event(
        db,
        actor_id=auth.user.id,
        action="ai.policy_deleted",
        resource_type="policy_document",
        resource_id=policy_id,
        ip_address=auth.ip_address,
        metadata={"title": title},
    )
    db.commit()
