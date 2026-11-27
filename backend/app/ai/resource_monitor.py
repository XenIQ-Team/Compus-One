"""Thread-safe local CPU & memory telemetry monitor for the AI subsystem."""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psutil  # type: ignore[import-untyped]


@dataclass(frozen=True)
class InferenceEvent:
    """Bounded PII-free inference telemetry event."""

    task_type: str
    inference_mode: str
    latency_ms: float
    success: bool
    timestamp: str


class AiResourceMonitor:
    """Tracks local CPU process RSS, inference latency, fallback counts, and model footprint."""

    def __init__(self, *, max_events: int = 50) -> None:
        self._lock = threading.Lock()
        self._total_inferences = 0
        self._fallback_inferences = 0
        self._failed_inferences = 0
        self._total_latency_ms = 0.0
        self._events: deque[InferenceEvent] = deque(maxlen=max_events)
        self._process = psutil.Process()

    def record_inference(
        self,
        *,
        task_type: str,
        inference_mode: str,
        latency_ms: float,
        success: bool = True,
    ) -> None:
        with self._lock:
            self._total_inferences += 1
            self._total_latency_ms += max(0.0, latency_ms)
            if inference_mode != "ml_model":
                self._fallback_inferences += 1
            if not success:
                self._failed_inferences += 1
            self._events.append(
                InferenceEvent(
                    task_type=task_type,
                    inference_mode=inference_mode,
                    latency_ms=round(latency_ms, 3),
                    success=success,
                    timestamp=datetime.now(UTC).isoformat(),
                )
            )

    def snapshot(self, *, models_dir: Path, max_memory_mb: int) -> dict[str, Any]:
        rss_bytes = int(self._process.memory_info().rss)
        rss_mb = round(rss_bytes / (1024.0 * 1024.0), 2)
        vm = psutil.virtual_memory()
        avail_mb = round(int(vm.available) / (1024.0 * 1024.0), 2)
        cpu_cores = int(psutil.cpu_count(logical=True) or 1)
        cpu_pct = round(float(self._process.cpu_percent(interval=None)), 2)

        models_bytes = 0
        if models_dir.exists():
            models_bytes = sum(f.stat().st_size for f in models_dir.glob("*.joblib") if f.is_file())

        with self._lock:
            total = self._total_inferences
            fallbacks = self._fallback_inferences
            failed = self._failed_inferences
            avg_ms = round(self._total_latency_ms / total, 3) if total > 0 else 0.0

        return {
            "process_rss_mb": rss_mb,
            "system_ram_available_mb": avail_mb,
            "cpu_logical_cores": cpu_cores,
            "process_cpu_percent": cpu_pct,
            "models_disk_kb": round(models_bytes / 1024.0, 2),
            "within_memory_budget": rss_mb <= float(max_memory_mb),
            "total_inferences": total,
            "fallback_inferences": fallbacks,
            "failed_inferences": failed,
            "avg_latency_ms": avg_ms,
        }


ai_resource_monitor = AiResourceMonitor()
