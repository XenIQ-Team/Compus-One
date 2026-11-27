"""CPU-only scikit-learn classifiers, TF-IDF similarity ranking, and deterministic fallbacks."""

from __future__ import annotations

import hashlib
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib  # type: ignore[import-untyped]
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer  # type: ignore[import-untyped]
from sklearn.linear_model import LogisticRegression  # type: ignore[import-untyped]
from sklearn.metrics import accuracy_score, f1_score  # type: ignore[import-untyped]
from sklearn.metrics.pairwise import cosine_similarity  # type: ignore[import-untyped]
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split  # type: ignore[import-untyped]
from sklearn.pipeline import Pipeline  # type: ignore[import-untyped]

from app.ai.preprocessing import normalize_text

MIN_TRAIN_SAMPLES = 8
MIN_CLASSES = 2

KNOWN_LIMITATIONS: list[str] = [
    (
        "No OCR engine is bundled: scanned/image-only PDFs without embedded text yield needs_ocr=True "
        "and rely on filename heuristics."
    ),
    (
        "Supervised scikit-learn models require at least 8 labelled samples across >= 2 classes; "
        "below that threshold, inference falls back transparently to TF-IDF cosine similarity or keyword rules."
    ),
    (
        "Classical bag-of-words / n-gram TF-IDF models capture lexical phrasing rather than deep semantic "
        "paraphrases or cross-language synonyms."
    ),
    (
        "All AI outputs are strictly advisory; human administrators/teachers hold exclusive authority to "
        "approve, reject, or issue official records."
    ),
]

_DOC_TYPE_RULES: dict[str, tuple[str, ...]] = {
    "enrollment_certificate": ("enrollment", "enrolled", "active student", "registration", "certifies enrollment"),
    "attendance_certificate": ("attendance", "present", "school attendance", "lecture", "class attendance"),
    "academic_transcript": ("transcript", "grade", "grades", "gpa", "credits", "semester", "coursework"),
    "administrative_attestation": ("attestation", "embassy", "visa", "good standing", "scholarship", "certification"),
    "supporting_attachment": ("passport", "identity", "receipt", "medical", "supporting", "attachment", "letter"),
}

_PRIORITY_URGENT_WORDS = ("urgent", "emergency", "immediate", "today", "deadline tomorrow", "expiring")
_PRIORITY_HIGH_WORDS = ("visa", "embassy", "scholarship", "graduation", "deadline", "soon", "asap")


@dataclass(frozen=True)
class ModelTrainingOutcome:
    """Honest training & cross-validation outcome for a local scikit-learn model."""

    model_name: str
    algorithm: str
    status: str  # "ready" | "insufficient_data" | "failed"
    sample_count: int
    class_count: int
    metrics: dict[str, Any]
    limitations: list[str]
    artifact_path: str | None
    artifact_sha256: str | None


def train_text_classifier(
    texts: list[str],
    labels: list[str],
    *,
    model_name: str,
    artifact_path: Path,
) -> ModelTrainingOutcome:
    """Train a local CPU TF-IDF + LogisticRegression classifier with honest evaluation metrics."""
    cleaned_pairs = [
        (normalize_text(t), str(lbl).strip())
        for t, lbl in zip(texts, labels, strict=True)
        if normalize_text(t)
    ]
    norm_texts = [p[0] for p in cleaned_pairs]
    norm_labels = [p[1] for p in cleaned_pairs]

    counts = Counter(norm_labels)
    sample_count = len(norm_texts)
    class_count = len(counts)
    limitations: list[str] = []

    if sample_count < MIN_TRAIN_SAMPLES or class_count < MIN_CLASSES:
        limitations.append(
            f"Insufficient labelled data for '{model_name}': observed {sample_count} samples across "
            f"{class_count} class(es); minimum required is {MIN_TRAIN_SAMPLES} samples across {MIN_CLASSES} classes."
        )
        return ModelTrainingOutcome(
            model_name=model_name,
            algorithm="TfidfVectorizer(1,2) + LogisticRegression(balanced)",
            status="insufficient_data",
            sample_count=sample_count,
            class_count=class_count,
            metrics={},
            limitations=limitations,
            artifact_path=None,
            artifact_sha256=None,
        )

    t0 = time.perf_counter()
    pipeline = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=3000, sublinear_tf=True)),
            ("clf", LogisticRegression(max_iter=500, class_weight="balanced", random_state=42)),
        ]
    )

    min_class_n = min(counts.values())
    metrics: dict[str, Any] = {"min_class_samples": min_class_n}

    if min_class_n >= 3:
        n_splits = min(5, min_class_n)
        cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
        preds = cross_val_predict(pipeline, norm_texts, norm_labels, cv=cv)
        metrics["eval_strategy"] = f"stratified_{n_splits}fold_cv"
        metrics["accuracy"] = round(float(accuracy_score(norm_labels, preds)), 4)
        metrics["macro_f1"] = round(float(f1_score(norm_labels, preds, average="macro", zero_division=0)), 4)
    elif min_class_n == 2 and sample_count >= class_count * 2:
        x_tr, x_te, y_tr, y_te = train_test_split(
            norm_texts,
            norm_labels,
            test_size=max(class_count, round(sample_count * 0.25)),
            stratify=norm_labels,
            random_state=42,
        )
        eval_pipe = Pipeline(
            [
                ("tfidf", TfidfVectorizer(ngram_range=(1, 2), max_features=3000, sublinear_tf=True)),
                ("clf", LogisticRegression(max_iter=500, class_weight="balanced", random_state=42)),
            ]
        )
        eval_pipe.fit(x_tr, y_tr)
        preds = eval_pipe.predict(x_te)
        metrics["eval_strategy"] = "stratified_holdout"
        metrics["accuracy"] = round(float(accuracy_score(y_te, preds)), 4)
        metrics["macro_f1"] = round(float(f1_score(y_te, preds, average="macro", zero_division=0)), 4)
        limitations.append("Smallest class has only 2 samples; holdout split accuracy has high variance.")
    else:
        metrics["eval_strategy"] = "train_fit_only_insufficient_strata"
        limitations.append(
            "At least one class has < 2 samples; honest cross-validation skipped and no accuracy claimed."
        )

    pipeline.fit(norm_texts, norm_labels)
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, artifact_path, compress=3)
    train_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    raw_bytes = artifact_path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()

    metrics["train_latency_ms"] = train_ms
    metrics["artifact_size_kb"] = round(len(raw_bytes) / 1024.0, 2)

    return ModelTrainingOutcome(
        model_name=model_name,
        algorithm="TfidfVectorizer(1,2) + LogisticRegression(balanced)",
        status="ready",
        sample_count=sample_count,
        class_count=class_count,
        metrics=metrics,
        limitations=limitations,
        artifact_path=str(artifact_path),
        artifact_sha256=sha256,
    )


def predict_with_artifact(
    artifact_path: Path,
    text: str,
) -> tuple[str, float, list[tuple[str, float]]]:
    """Run CPU inference using a persisted joblib scikit-learn pipeline."""
    norm = normalize_text(text)
    if not norm:
        raise ValueError("Input text is empty after normalization.")
    pipeline = joblib.load(artifact_path)
    probs = np.asarray(pipeline.predict_proba([norm])[0], dtype=float)
    classes = [str(c) for c in pipeline.classes_]
    ranked_idx = np.argsort(-probs)
    top_candidates = [(classes[int(i)], round(float(probs[int(i)]), 4)) for i in ranked_idx[:3]]
    best_label, best_prob = top_candidates[0]
    return best_label, best_prob, top_candidates


def fallback_classify_document(text: str, filename: str) -> tuple[str, float, list[tuple[str, float]], str]:
    """Deterministic lexical fallback when no trained ML classifier is active or text is sparse."""
    haystack = normalize_text(f"{filename} {text}").lower()
    scores: dict[str, int] = {}
    for doc_type, keywords in _DOC_TYPE_RULES.items():
        hits = sum(1 for kw in keywords if kw in haystack)
        if hits > 0:
            scores[doc_type] = hits

    if not scores:
        return "general_document", 0.3, [("general_document", 0.3)], "rule_fallback"

    total = float(sum(scores.values()))
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    top_candidates = [(lbl, round(min(0.88, 0.35 + (cnt / total) * 0.5), 4)) for lbl, cnt in ranked[:3]]
    return top_candidates[0][0], top_candidates[0][1], top_candidates, "rule_fallback"


def fallback_categorize_request(
    text: str,
    service_catalog: list[dict[str, str]],
) -> tuple[str, float, list[tuple[str, float]], str]:
    """TF-IDF cosine similarity fallback against active administrative services, or lexical rules."""
    norm_q = normalize_text(text)
    if service_catalog and norm_q:
        corpus = [
            normalize_text(f"{s.get('category', '')} {s.get('title', '')} {s.get('description', '')}")
            for s in service_catalog
        ]
        try:
            vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
            mat = vec.fit_transform(corpus + [norm_q])
            sims = cosine_similarity(mat[-1], mat[:-1])[0]
            cat_scores: dict[str, float] = {}
            for svc, sim in zip(service_catalog, sims, strict=True):
                cat = svc.get("category") or svc.get("title") or "General"
                cat_scores[cat] = max(cat_scores.get(cat, 0.0), float(sim))
            ranked = sorted(cat_scores.items(), key=lambda kv: kv[1], reverse=True)
            if ranked and ranked[0][1] > 0.0:
                top_candidates = [(lbl, round(min(0.95, sc), 4)) for lbl, sc in ranked[:3]]
                return top_candidates[0][0], top_candidates[0][1], top_candidates, "tfidf_similarity"
        except ValueError:
            pass

    lbl, conf, cands, _ = fallback_classify_document(norm_q, "")
    return lbl, conf, cands, "rule_fallback"


def suggest_priority(text: str, *, current_priority: str = "normal") -> str:
    """Advisory priority hint derived strictly from textual urgency cues."""
    lower = normalize_text(text).lower()
    if any(w in lower for w in _PRIORITY_URGENT_WORDS):
        return "urgent"
    if any(w in lower for w in _PRIORITY_HIGH_WORDS):
        return "high"
    return current_priority or "normal"


def rank_tfidf_documents(
    query: str,
    corpus: list[dict[str, Any]],
    *,
    top_k: int = 10,
) -> list[dict[str, Any]]:
    """Rank arbitrary searchable items via local TF-IDF cosine similarity + token fallback."""
    norm_q = normalize_text(query)
    if not norm_q or not corpus:
        return []

    texts = [normalize_text(f"{item.get('title', '')} {item.get('category', '')} {item.get('text', '')}") for item in corpus]
    scores: list[float] = [0.0] * len(corpus)

    try:
        vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        mat = vec.fit_transform(texts + [norm_q])
        sims = cosine_similarity(mat[-1], mat[:-1])[0]
        scores = [float(s) for s in sims]
    except ValueError:
        pass

    q_tokens = [tok for tok in norm_q.lower().split() if len(tok) >= 2]
    results: list[dict[str, Any]] = []
    for item, sim in zip(corpus, scores, strict=True):
        combined_lower = normalize_text(f"{item.get('title', '')} {item.get('text', '')}").lower()
        overlap = sum(1 for tok in q_tokens if tok in combined_lower)
        lexical_score = (overlap / len(q_tokens)) * 0.35 if q_tokens else 0.0
        final_score = max(sim, lexical_score)
        if final_score > 0.02:
            raw_txt = str(item.get("text") or item.get("title") or "")
            snippet = raw_txt[:180].strip() + ("..." if len(raw_txt) > 180 else "")
            results.append(
                {
                    **item,
                    "score": round(min(1.0, final_score), 4),
                    "snippet": snippet,
                }
            )

    results.sort(key=lambda r: float(r["score"]), reverse=True)
    return results[:top_k]


def find_similar_requests(
    target_text: str,
    candidates: list[dict[str, Any]],
    *,
    threshold: float = 0.25,
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Detect historically similar or potential duplicate requests via TF-IDF cosine similarity."""
    norm_t = normalize_text(target_text)
    if not norm_t or not candidates:
        return []
    cand_texts = [normalize_text(str(c.get("text", ""))) for c in candidates]
    try:
        vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
        mat = vec.fit_transform(cand_texts + [norm_t])
        sims = cosine_similarity(mat[-1], mat[:-1])[0]
    except ValueError:
        return []

    matches: list[dict[str, Any]] = []
    for cand, sim in zip(candidates, sims, strict=True):
        val = round(float(sim), 4)
        if val >= threshold:
            matches.append(
                {
                    "request_id": cand["request_id"],
                    "reference_code": cand["reference_code"],
                    "service_title": cand["service_title"],
                    "status": cand["status"],
                    "similarity_score": val,
                }
            )
    matches.sort(key=lambda m: float(m["similarity_score"]), reverse=True)
    return matches[:top_k]


def check_request_completeness(
    request_payload: dict[str, Any],
    form_schema: dict[str, Any],
    attachments_info: list[dict[str, Any]],
    *,
    requires_teacher_endorsement: bool,
    course_id: str | None,
) -> dict[str, Any]:
    """Verify request payload fields, course endorsement link, and attachment readability."""
    required_fields = form_schema.get("fields") or form_schema.get("required") or []
    if not isinstance(required_fields, list):
        required_fields = []

    missing_fields: list[str] = []
    checks: list[dict[str, Any]] = []
    warnings: list[str] = []

    for field in required_fields:
        fname = str(field)
        val = request_payload.get(fname)
        present = val is not None and str(val).strip() != ""
        if not present:
            missing_fields.append(fname)
        checks.append(
            {
                "check": f"field:{fname}",
                "passed": present,
                "detail": "Provided" if present else f"Missing or empty field '{fname}'.",
            }
        )

    reason_text = str(request_payload.get("reason") or request_payload.get("notes") or "").strip()
    has_meaningful_reason = len(reason_text) >= 5
    checks.append(
        {
            "check": "purpose_detail",
            "passed": has_meaningful_reason,
            "detail": (
                f"Purpose statement length: {len(reason_text)} chars."
                if has_meaningful_reason
                else "Stated reason/notes is brief (< 5 characters); reviewer may request clarification."
            ),
        }
    )
    if not has_meaningful_reason:
        warnings.append("Reason/notes is very short or empty.")

    if requires_teacher_endorsement:
        has_course = bool(course_id)
        checks.append(
            {
                "check": "course_endorsement_link",
                "passed": has_course,
                "detail": "Course linked for teacher endorsement."
                if has_course
                else "Service requires teacher endorsement, but no course is linked.",
            }
        )
        if not has_course:
            warnings.append("Missing course selection for teacher-endorsed service.")

    requires_att = bool(form_schema.get("requires_attachment", False))
    if requires_att:
        has_att = len(attachments_info) > 0
        checks.append(
            {
                "check": "supporting_attachment",
                "passed": has_att,
                "detail": f"{len(attachments_info)} attachment(s) present."
                if has_att
                else "Template specifies supporting attachment, none uploaded yet.",
            }
        )
        if not has_att:
            missing_fields.append("attachment")

    for att in attachments_info:
        if att.get("needs_ocr"):
            warnings.append(
                f"Attachment '{att.get('filename')}' has scanned/image pages without embedded text (OCR unavailable)."
            )

    passed_count = sum(1 for c in checks if c["passed"])
    score = round(passed_count / len(checks), 4) if checks else 1.0
    is_complete = len(missing_fields) == 0 and (not requires_teacher_endorsement or bool(course_id))

    return {
        "is_complete": is_complete,
        "completeness_score": score,
        "missing_fields": sorted(set(missing_fields)),
        "warnings": warnings,
        "checks": checks,
    }
