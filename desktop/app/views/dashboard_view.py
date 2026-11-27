"""Live administrative and faculty dashboard backed by persisted backend metrics."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import (
    CampusBadge,
    CampusButton,
    CampusCard,
    CampusEmptyState,
    CampusErrorBanner,
    CampusLoadingState,
    CampusSeparator,
    CampusTable,
)
from app.state import SessionState


class _KpiCard(CampusCard):
    def __init__(self, label: str, parent: QWidget | None = None) -> None:
        super().__init__(parent=parent)
        self.caption = QLabel(label)
        self.caption.setProperty("role", "muted")
        self.value_lbl = QLabel("—")
        self.value_lbl.setProperty("role", "title")
        self.body_layout.addWidget(self.caption)
        self.body_layout.addWidget(self.value_lbl)

    def set_value(self, value: int | str) -> None:
        self.value_lbl.setText(str(value))


class DashboardView(QWidget):
    """Role-aware live dashboard displaying real SQLite KPIs, status counts, and recent activity."""

    navigate_requested = Signal(str)

    def __init__(
        self,
        session: SessionState,
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.session = session
        self.api_client = api_client
        self.runner = runner

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        head = QHBoxLayout()
        t_col = QVBoxLayout()
        t_col.setSpacing(2)
        self.title_lbl = QLabel("Institutional Dashboard")
        self.title_lbl.setProperty("role", "title")
        self.subtitle_lbl = QLabel("Live operational metrics retrieved from the CAMPUS ONE database.")
        self.subtitle_lbl.setProperty("role", "muted")
        t_col.addWidget(self.title_lbl)
        t_col.addWidget(self.subtitle_lbl)
        head.addLayout(t_col, 1)

        self.refresh_btn = CampusButton("Refresh", variant="solid")
        self.refresh_btn.clicked.connect(self.refresh)
        head.addWidget(self.refresh_btn)
        root.addLayout(head)

        self.error_banner = CampusErrorBanner()
        self.error_banner.retry_button.clicked.connect(self.refresh)
        root.addWidget(self.error_banner)

        self.loading = CampusLoadingState("Loading dashboard metrics...")
        self.loading.setVisible(False)
        root.addWidget(self.loading)

        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(12)
        self.kpi_students = _KpiCard("Students")
        self.kpi_teachers = _KpiCard("Teachers")
        self.kpi_courses = _KpiCard("Courses")
        self.kpi_pending = _KpiCard("Pending Requests")
        self.kpi_processed = _KpiCard("Processed Requests")
        self.kpi_clients = _KpiCard("Online LAN Clients")

        kpi_grid.addWidget(self.kpi_students, 0, 0)
        kpi_grid.addWidget(self.kpi_teachers, 0, 1)
        kpi_grid.addWidget(self.kpi_courses, 0, 2)
        kpi_grid.addWidget(self.kpi_pending, 1, 0)
        kpi_grid.addWidget(self.kpi_processed, 1, 1)
        kpi_grid.addWidget(self.kpi_clients, 1, 2)
        root.addLayout(kpi_grid)

        mid_row = QHBoxLayout()
        mid_row.setSpacing(16)

        # Request Status Breakdown Card
        status_card = CampusCard()
        sh = QLabel("Request Pipeline Breakdown")
        sh.setProperty("role", "heading")
        status_card.body_layout.addWidget(sh)
        status_card.body_layout.addWidget(CampusSeparator())
        self.status_badges_layout = QHBoxLayout()
        self.status_badges_layout.setSpacing(8)
        status_card.body_layout.addLayout(self.status_badges_layout)

        self.quick_actions_row = QHBoxLayout()
        self.quick_actions_row.setSpacing(8)
        self.qa_requests_btn = CampusButton("Open Request Queue", variant="default")
        self.qa_requests_btn.clicked.connect(lambda: self.navigate_requested.emit("requests"))
        self.qa_students_btn = CampusButton("Manage Students", variant="default")
        self.qa_students_btn.clicked.connect(lambda: self.navigate_requested.emit("students"))
        self.qa_notifs_btn = CampusButton("Notifications & Announcements", variant="default")
        self.qa_notifs_btn.clicked.connect(lambda: self.navigate_requested.emit("notifications"))
        self.quick_actions_row.addWidget(self.qa_requests_btn)
        self.quick_actions_row.addWidget(self.qa_students_btn)
        self.quick_actions_row.addWidget(self.qa_notifs_btn)
        self.quick_actions_row.addStretch(1)
        status_card.body_layout.addLayout(self.quick_actions_row)
        mid_row.addWidget(status_card, 1)

        # Operational Health Card
        ops_card = CampusCard()
        oh = QLabel("Backend Service Status")
        oh.setProperty("role", "heading")
        ops_card.body_layout.addWidget(oh)
        ops_card.body_layout.addWidget(CampusSeparator())
        self.ops_status_badge = CampusBadge("Checking...", tone="neutral")
        self.ops_detail_lbl = QLabel("—")
        self.ops_detail_lbl.setProperty("role", "mono")
        self.ops_detail_lbl.setWordWrap(True)
        ops_card.body_layout.addWidget(self.ops_status_badge, 0, Qt.AlignmentFlag.AlignLeft)
        ops_card.body_layout.addWidget(self.ops_detail_lbl)
        ops_card.body_layout.addStretch(1)
        mid_row.addWidget(ops_card, 1)
        root.addLayout(mid_row)

        # Recent Activity Card
        act_card = CampusCard()
        ah = QLabel("Recent Persisted Activity")
        ah.setProperty("role", "heading")
        act_card.body_layout.addWidget(ah)
        self.activity_empty = CampusEmptyState(
            "No activity recorded yet",
            "Administrative actions, enrollments, and request status transitions will appear here.",
        )
        self.activity_empty.setVisible(False)
        self.activity_table = CampusTable(["Timestamp", "Actor", "Action", "Resource"])
        act_card.body_layout.addWidget(self.activity_empty)
        act_card.body_layout.addWidget(self.activity_table, 1)
        root.addWidget(act_card, 1)

    def refresh(self) -> None:
        if not self.session.is_authenticated:
            return
        self.error_banner.clear()
        self.loading.setVisible(True)
        self.refresh_btn.setEnabled(False)

        if self.session.is_teacher:
            self.title_lbl.setText("Faculty Dashboard")
            self.kpi_students.caption.setText("My Enrolled Students")
            self.kpi_courses.caption.setText("My Assigned Courses")
            self.kpi_clients.caption.setText("Unread Notifications")
        else:
            self.title_lbl.setText("Administrative Dashboard")
            self.kpi_students.caption.setText("Students")
            self.kpi_courses.caption.setText("Courses")
            self.kpi_clients.caption.setText("Online LAN Clients")

        def _fetch() -> tuple[dict[str, Any], dict[str, Any]]:
            dash = self.api_client.get_dashboard()
            health = self.api_client.get_health()
            return dash, health

        self.runner.submit(_fetch, self._on_loaded, self._on_error)

    def _on_loaded(self, result: tuple[dict[str, Any], dict[str, Any]]) -> None:
        dash, health = result
        self.loading.setVisible(False)
        self.refresh_btn.setEnabled(True)

        self.kpi_students.set_value(dash.get("students_total", 0))
        self.kpi_teachers.set_value(dash.get("teachers_total", 0))
        self.kpi_courses.set_value(dash.get("courses_total", 0))
        self.kpi_pending.set_value(dash.get("pending_requests", 0))
        self.kpi_processed.set_value(dash.get("processed_requests", 0))
        if self.session.is_teacher:
            self.kpi_clients.set_value(dash.get("unread_notifications", 0))
        else:
            self.kpi_clients.set_value(dash.get("online_clients", 0))

        while self.status_badges_layout.count():
            item = self.status_badges_layout.takeAt(0)
            w = item.widget() if item else None
            if w:
                w.deleteLater()

        by_status: dict[str, int] = dict(dash.get("requests_by_status") or {})
        tones = {
            "submitted": "info",
            "in_review": "info",
            "action_required": "warning",
            "approved": "success",
            "issued": "success",
            "completed": "success",
            "rejected": "destructive",
            "cancelled": "neutral",
        }
        for key in ("submitted", "in_review", "action_required", "approved", "issued", "completed", "rejected", "cancelled"):
            cnt = int(by_status.get(key, 0))
            badge = CampusBadge(f"{key}: {cnt}", tone=tones.get(key, "neutral"))  # type: ignore[arg-type]
            self.status_badges_layout.addWidget(badge)
        self.status_badges_layout.addStretch(1)

        db_info = health.get("database") or {}
        is_ok = health.get("status") == "ok" and db_info.get("ok")
        self.ops_status_badge.set_tone(
            "Online · WAL Ready" if is_ok else "Degraded",
            "success" if is_ok else "warning",
        )
        self.ops_detail_lbl.setText(
            f"v{health.get('version', '?')} ({health.get('environment', '')}) · "
            f"Uptime {float(health.get('uptime_seconds', 0)):.1f}s · "
            f"SQLite {db_info.get('sqlite_version', '?')} ({db_info.get('journal_mode', '?').upper()})"
        )

        activities: list[dict[str, Any]] = list(dash.get("recent_activity") or [])
        if not activities:
            self.activity_empty.setVisible(True)
            self.activity_table.setVisible(False)
        else:
            self.activity_empty.setVisible(False)
            self.activity_table.setVisible(True)
            rows = [
                [
                    str(a.get("created_at", ""))[:19].replace("T", " "),
                    str(a.get("actor_name") or "System"),
                    str(a.get("action", "")),
                    f"{a.get('resource_type', '')} ({str(a.get('resource_id') or '')[:8]})",
                ]
                for a in activities
            ]
            self.activity_table.set_rows(["Timestamp", "Actor", "Action", "Resource"], rows, activities)

    def _on_error(self, exc: Exception) -> None:
        self.loading.setVisible(False)
        self.refresh_btn.setEnabled(True)
        msg = exc.message if isinstance(exc, ApiError) else str(exc)
        self.error_banner.show_error(msg, show_retry=True)
