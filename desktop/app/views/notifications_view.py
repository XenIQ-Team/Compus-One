"""Notifications inbox, institutional/course announcements, and targeted broadcast console (M12)."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPlainTextEdit, QTabWidget, QVBoxLayout, QWidget

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import (
    CampusButton,
    CampusCard,
    CampusCheckbox,
    CampusDialog,
    CampusEmptyState,
    CampusErrorBanner,
    CampusField,
    CampusInput,
    CampusLoadingState,
    CampusSelect,
    CampusTable,
    CampusTextarea,
)
from app.state import SessionState


class NotificationsView(QWidget):
    """Per-user notifications, announcements feed/publishing, and alert broadcast."""

    unread_count_changed = Signal(int)

    def __init__(
        self,
        session: SessionState,
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.session = session
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb
        self._courses: list[dict[str, Any]] = []
        self._contacts: list[dict[str, Any]] = []
        self._threads: list[dict[str, Any]] = []
        self._active_thread_id: str | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        head = QHBoxLayout()
        tc = QVBoxLayout()
        tc.setSpacing(2)
        title = QLabel("Notifications, Announcements & Messages")
        title.setProperty("role", "title")
        sub = QLabel(
            "Read inbox alerts, publish institutional/course announcements, broadcast notifications, and message participants."
        )
        sub.setProperty("role", "muted")
        tc.addWidget(title)
        tc.addWidget(sub)
        head.addLayout(tc, 1)
        self.refresh_btn = CampusButton("Refresh", variant="default")
        self.refresh_btn.clicked.connect(self.refresh)
        head.addWidget(self.refresh_btn)
        root.addLayout(head)

        self.error_banner = CampusErrorBanner()
        self.error_banner.retry_button.clicked.connect(self.refresh)
        root.addWidget(self.error_banner)

        self.loading = CampusLoadingState("Loading notifications and announcements...")
        self.loading.setVisible(False)
        root.addWidget(self.loading)

        self.tabs = QTabWidget()
        self.tabs.setProperty("data-slot", "tabs")

        # Tab 1: Inbox
        n_tab = QWidget()
        nl = QVBoxLayout(n_tab)
        nb = QHBoxLayout()
        self.mark_read_btn = CampusButton("Mark Selected Read", variant="default")
        self.mark_read_btn.setEnabled(False)
        self.mark_read_btn.clicked.connect(self._on_mark_read)
        self.mark_all_btn = CampusButton("Mark All Read", variant="solid")
        self.mark_all_btn.clicked.connect(self._on_mark_all_read)
        nb.addWidget(self.mark_read_btn)
        nb.addWidget(self.mark_all_btn)
        nb.addStretch(1)
        nl.addLayout(nb)
        self.notif_empty = CampusEmptyState("Inbox is empty", "Notifications will appear here when events occur.")
        self.notif_empty.setVisible(False)
        nl.addWidget(self.notif_empty)
        self.notif_table = CampusTable(["Status", "Kind", "Title", "Message", "Created"])
        self.notif_table.itemSelectionChanged.connect(
            lambda: self.mark_read_btn.setEnabled(self.notif_table.selected_row_data() is not None)
        )
        self.notif_table.row_activated.connect(self._on_inspect_notification)
        nl.addWidget(self.notif_table, 1)
        self.tabs.addTab(n_tab, "My Notifications")

        # Tab 2: Announcements
        a_tab = QWidget()
        al = QVBoxLayout(a_tab)
        ab = QHBoxLayout()
        self.publish_ann_btn = CampusButton("Publish Announcement", variant="solid")
        self.publish_ann_btn.clicked.connect(self._on_publish_announcement)
        self.read_ann_btn = CampusButton("Mark Announcement Read", variant="default")
        self.read_ann_btn.setEnabled(False)
        self.read_ann_btn.clicked.connect(self._on_mark_ann_read)
        ab.addWidget(self.publish_ann_btn)
        ab.addWidget(self.read_ann_btn)
        ab.addStretch(1)
        al.addLayout(ab)
        self.ann_empty = CampusEmptyState("No announcements published", "Publish the first announcement above.")
        self.ann_empty.setVisible(False)
        al.addWidget(self.ann_empty)
        self.ann_table = CampusTable(["Pinned", "Scope", "Title", "Author", "Read", "Published"])
        self.ann_table.itemSelectionChanged.connect(
            lambda: self.read_ann_btn.setEnabled(self.ann_table.selected_row_data() is not None)
        )
        self.ann_table.row_activated.connect(self._on_inspect_announcement)
        al.addWidget(self.ann_table, 1)
        self.tabs.addTab(a_tab, "Announcements")

        # Tab 3: Broadcast
        b_tab = QWidget()
        bl = QVBoxLayout(b_tab)
        b_card = CampusCard()
        self.b_scope = CampusSelect()
        self.b_scope.currentIndexChanged.connect(self._sync_broadcast_targets)
        self.b_target = CampusSelect()
        self.b_title = CampusInput(placeholder="Alert headline")
        self.b_body = CampusTextarea(placeholder="Detailed notification message...")
        self.b_send_btn = CampusButton("Send Notification Broadcast", variant="solid")
        self.b_send_btn.clicked.connect(self._on_send_broadcast)

        b_card.body_layout.addWidget(CampusField("Audience Scope", control=self.b_scope))
        self.b_target_field = CampusField("Target Role / Course", control=self.b_target)
        b_card.body_layout.addWidget(self.b_target_field)
        b_card.body_layout.addWidget(CampusField("Title", control=self.b_title))
        b_card.body_layout.addWidget(CampusField("Body", control=self.b_body))
        b_card.body_layout.addWidget(self.b_send_btn)
        bl.addWidget(b_card)
        bl.addStretch(1)
        self.tabs.addTab(b_tab, "Broadcast Alert")

        # Tab 4: Scoped Threaded Messages (M12)
        m_tab = QWidget()
        ml = QVBoxLayout(m_tab)
        ml.setSpacing(10)
        mb = QHBoxLayout()
        self.new_msg_btn = CampusButton("New Message", variant="solid")
        self.new_msg_btn.clicked.connect(self._on_new_message)
        self.mark_thread_read_btn = CampusButton("Mark Thread Read", variant="default")
        self.mark_thread_read_btn.setEnabled(False)
        self.mark_thread_read_btn.clicked.connect(self._on_mark_thread_read)
        mb.addWidget(self.new_msg_btn)
        mb.addWidget(self.mark_thread_read_btn)
        mb.addStretch(1)
        ml.addLayout(mb)

        self.msg_empty = CampusEmptyState(
            "No message threads yet",
            "Start a scoped conversation with authorized students, faculty, or administrators.",
        )
        self.msg_empty.setVisible(False)
        ml.addWidget(self.msg_empty)

        self.threads_table = CampusTable(["Unread", "Counterpart", "Role", "Request", "Last Message", "Updated"])
        self.threads_table.itemSelectionChanged.connect(self._on_thread_selected)
        ml.addWidget(self.threads_table, 1)

        thread_card = CampusCard(muted=True)
        self.thread_header_lbl = QLabel("Select a thread above to read messages and reply.")
        self.thread_header_lbl.setProperty("role", "subtitle")
        thread_card.body_layout.addWidget(self.thread_header_lbl)
        self.thread_transcript = QPlainTextEdit()
        self.thread_transcript.setProperty("role", "log-viewer")
        self.thread_transcript.setReadOnly(True)
        self.thread_transcript.setMinimumHeight(130)
        thread_card.body_layout.addWidget(self.thread_transcript)
        reply_row = QHBoxLayout()
        reply_row.setSpacing(8)
        self.reply_input = CampusInput(placeholder="Write a reply in this thread...")
        self.reply_input.returnPressed.connect(self._on_send_reply)
        self.send_reply_btn = CampusButton("Send Reply", variant="solid")
        self.send_reply_btn.setEnabled(False)
        self.send_reply_btn.clicked.connect(self._on_send_reply)
        reply_row.addWidget(self.reply_input, 1)
        reply_row.addWidget(self.send_reply_btn)
        thread_card.body_layout.addLayout(reply_row)
        ml.addWidget(thread_card)
        self.tabs.addTab(m_tab, "Messages")

        root.addWidget(self.tabs, 1)

    def _populate_broadcast_scopes(self) -> None:
        if self.session.is_admin_or_above:
            self.b_scope.set_items([("All Active Users", "all"), ("By Role", "role"), ("Course Enrolled Students", "course")])
        else:
            self.b_scope.set_items([("Assigned Course Students", "course")])
        self._sync_broadcast_targets()

    def _sync_broadcast_targets(self) -> None:
        scope = str(self.b_scope.currentData() or "")
        if scope == "role":
            self.b_target_field.setVisible(True)
            self.b_target.set_items([("Students", "student"), ("Teachers", "teacher"), ("Administrators", "admin")])
        elif scope == "course":
            self.b_target_field.setVisible(True)
            self.b_target.set_items([(f"{c['code']} — {c['title']}", c["id"]) for c in self._courses])
        else:
            self.b_target_field.setVisible(False)

    def refresh(self) -> None:
        if not self.session.is_authenticated:
            return
        self.error_banner.clear()
        self.loading.setVisible(True)

        def _fetch():
            notifs = self.api_client.list_notifications(limit=100)
            anns = self.api_client.list_announcements(limit=50)
            courses = self.api_client.list_courses()
            threads = self.api_client.list_message_threads(limit=50)
            contacts = self.api_client.list_message_contacts()
            return notifs, anns, courses, threads, contacts

        self.runner.submit(_fetch, self._on_loaded, self._on_error)

    def _on_loaded(self, res: tuple) -> None:
        notifs_data, anns, self._courses, self._threads, self._contacts = res
        self.loading.setVisible(False)
        self._populate_broadcast_scopes()

        unread = int(notifs_data.get("unread_count", 0))
        self.unread_count_changed.emit(unread)
        items = list(notifs_data.get("items") or [])
        if not items:
            self.notif_empty.setVisible(True)
            self.notif_table.set_rows(["Status", "Kind", "Title", "Message", "Created"], [], [])
        else:
            self.notif_empty.setVisible(False)
            self.notif_table.set_rows(
                ["Status", "Kind", "Title", "Message", "Created"],
                [
                    [
                        "Read" if n["is_read"] else "Unread",
                        str(n["kind"]),
                        str(n["title"]),
                        str(n["body"]),
                        str(n["created_at"])[:19].replace("T", " "),
                    ]
                    for n in items
                ],
                items,
            )

        if not anns:
            self.ann_empty.setVisible(True)
            self.ann_table.set_rows(["Pinned", "Scope", "Title", "Author", "Read", "Published"], [], [])
        else:
            self.ann_empty.setVisible(False)
            self.ann_table.set_rows(
                ["Pinned", "Scope", "Title", "Author", "Read", "Published"],
                [
                    [
                        "Pinned" if a["is_pinned"] else "—",
                        str(a["scope_type"]),
                        str(a["title"]),
                        str(a.get("author_name") or "System"),
                        "Read" if a["is_read"] else "New",
                        str(a["published_at"])[:19].replace("T", " "),
                    ]
                    for a in anns
                ],
                anns,
            )

        if not self._threads:
            self.msg_empty.setVisible(True)
            self.threads_table.set_rows(["Unread", "Counterpart", "Role", "Request", "Last Message", "Updated"], [], [])
            self.thread_header_lbl.setText("Select a thread above to read messages and reply.")
            self.thread_transcript.clear()
            self._active_thread_id = None
            self.mark_thread_read_btn.setEnabled(False)
            self.send_reply_btn.setEnabled(False)
        else:
            self.msg_empty.setVisible(False)
            self.threads_table.set_rows(
                ["Unread", "Counterpart", "Role", "Request", "Last Message", "Updated"],
                [
                    [
                        str(t.get("unread_count", 0)),
                        str(t.get("counterpart_name", "")),
                        str(t.get("counterpart_role", "")),
                        str(t.get("request_reference_code") or "—"),
                        str(t.get("last_message_body", ""))[:80],
                        str(t.get("last_message_at", ""))[:19].replace("T", " "),
                    ]
                    for t in self._threads
                ],
                self._threads,
            )

    def _on_error(self, exc: Exception) -> None:
        self.loading.setVisible(False)
        self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=True)

    def _on_mark_read(self) -> None:
        n = self.notif_table.selected_row_data()
        if not n:
            return
        self.runner.submit(
            lambda: self.api_client.mark_notification_read(str(n["id"])),
            lambda _: self.refresh(),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_mark_all_read(self) -> None:
        self.runner.submit(
            self.api_client.mark_all_notifications_read,
            lambda r: (self.toast_cb(str(r.get("message", "Updated.")), "success"), self.refresh()),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_mark_ann_read(self) -> None:
        a = self.ann_table.selected_row_data()
        if not a:
            return
        self.runner.submit(
            lambda: self.api_client.mark_announcement_read(str(a["id"])),
            lambda _: (self.toast_cb("Announcement marked read.", "info"), self.refresh()),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_publish_announcement(self) -> None:
        dlg = CampusDialog("Publish Announcement", submit_text="Publish", parent=self)
        sc_sel = CampusSelect()
        if self.session.is_admin_or_above:
            sc_sel.set_items([("Campus-Wide", "campus"), ("Specific Role", "role"), ("Specific Course", "course")])
        else:
            sc_sel.set_items([("Assigned Course", "course")])
        tgt_sel = CampusSelect()
        tgt_field = CampusField("Target", control=tgt_sel)

        def _sync_tgt() -> None:
            sc = str(sc_sel.currentData() or "")
            if sc == "role":
                tgt_field.setVisible(True)
                tgt_sel.set_items([("Students", "student"), ("Teachers", "teacher")])
            elif sc == "course":
                tgt_field.setVisible(True)
                tgt_sel.set_items([(f"{c['code']} — {c['title']}", c["id"]) for c in self._courses])
            else:
                tgt_field.setVisible(False)

        sc_sel.currentIndexChanged.connect(_sync_tgt)
        _sync_tgt()
        t_in = CampusInput(placeholder="Announcement Title")
        b_in = CampusTextarea(placeholder="Announcement details...")
        pin_chk = CampusCheckbox("Pin to top of announcements", checked=False)
        dlg.body_layout.addWidget(CampusField("Scope", control=sc_sel))
        dlg.body_layout.addWidget(tgt_field)
        dlg.body_layout.addWidget(CampusField("Title", control=t_in))
        dlg.body_layout.addWidget(CampusField("Body", control=b_in))
        dlg.body_layout.addWidget(pin_chk)
        dlg.submit_btn.clicked.disconnect()

        def _do():
            sc = str(sc_sel.currentData())
            title_txt = t_in.text().strip()
            body_txt = b_in.toPlainText().strip()
            if len(title_txt) < 2 or len(body_txt) < 2:
                dlg.error_banner.show_error("Title and announcement body must be at least 2 characters.", False)
                return
            if sc != "campus" and not tgt_sel.currentData():
                dlg.error_banner.show_error("Select a valid target for this scope.", False)
                return
            payload = {
                "scope_type": sc,
                "scope_target_id": None if sc == "campus" else tgt_sel.currentData(),
                "title": title_txt,
                "body": body_txt,
                "is_pinned": pin_chk.isChecked(),
                "notify_audience": True,
            }
            dlg.submit_btn.setEnabled(False)
            self.runner.submit(
                lambda: self.api_client.create_announcement(payload),
                lambda _: (
                    dlg.submit_btn.setEnabled(True),
                    self.toast_cb("Announcement published.", "success"),
                    dlg.accept(),
                    self.refresh(),
                ),
                lambda e: (
                    dlg.submit_btn.setEnabled(True),
                    dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
                ),
            )

        dlg.submit_btn.clicked.connect(_do)
        dlg.exec()

    def _on_inspect_notification(self, row: dict[str, Any]) -> None:
        dlg = CampusDialog(
            title=str(row.get("title", "Notification")),
            subtitle=f"{row.get('kind', '')} · {str(row.get('created_at', ''))[:19].replace('T', ' ')}",
            show_submit=False,
            cancel_text="Close",
            parent=self,
        )
        lbl = QLabel(str(row.get("body") or "(No message body)"))
        lbl.setWordWrap(True)
        dlg.body_layout.addWidget(lbl)
        dlg.exec()

    def _on_inspect_announcement(self, row: dict[str, Any]) -> None:
        dlg = CampusDialog(
            title=str(row.get("title", "Announcement")),
            subtitle=f"Scope: {row.get('scope_type', '')} · By {row.get('author_name') or 'Administration'}",
            show_submit=False,
            cancel_text="Close",
            parent=self,
        )
        lbl = QLabel(str(row.get("body") or ""))
        lbl.setWordWrap(True)
        dlg.body_layout.addWidget(lbl)
        dlg.exec()

    def _on_thread_selected(self) -> None:
        row = self.threads_table.selected_row_data()
        if not row:
            self._active_thread_id = None
            self.mark_thread_read_btn.setEnabled(False)
            self.send_reply_btn.setEnabled(False)
            return
        thread_id = str(row["thread_id"])
        self._active_thread_id = thread_id
        self.mark_thread_read_btn.setEnabled(True)
        self.send_reply_btn.setEnabled(True)
        self._load_thread_detail(thread_id)

    def _load_thread_detail(self, thread_id: str) -> None:
        self.runner.submit(
            lambda: self.api_client.get_message_thread(thread_id),
            self._on_thread_detail_loaded,
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_thread_detail_loaded(self, detail: dict[str, Any]) -> None:
        ref = detail.get("request_reference_code")
        ref_txt = f" · Request {ref}" if ref else ""
        self.thread_header_lbl.setText(
            f"Conversation with {detail.get('counterpart_name')} ({detail.get('counterpart_role')}){ref_txt}"
        )
        lines = []
        for m in detail.get("messages") or []:
            ts = str(m.get("created_at", ""))[:19].replace("T", " ")
            lines.append(f"[{ts}] {m.get('sender_name')} ({m.get('sender_role')}): {m.get('body')}")
        self.thread_transcript.setPlainText("\n\n".join(lines))

    def _on_new_message(self) -> None:
        if not self._contacts:
            self.error_banner.show_error("No authorized messaging contacts available yet.", False)
            return
        dlg = CampusDialog("Start New Message Thread", submit_text="Send Message", min_width=480, parent=self)
        c_sel = CampusSelect()
        c_sel.set_items(
            [(f"{c['full_name']} ({c['institutional_id']} · {c['role']})", c["id"]) for c in self._contacts]
        )
        body_in = CampusTextarea(placeholder="Write your institutional message...")
        dlg.body_layout.addWidget(CampusField("Recipient (Role-Scoped)", control=c_sel))
        dlg.body_layout.addWidget(CampusField("Message", control=body_in))
        dlg.submit_btn.clicked.disconnect()

        def _do():
            body = body_in.toPlainText().strip()
            if not body:
                dlg.error_banner.show_error("Enter a message body before sending.", False)
                return
            dlg.submit_btn.setEnabled(False)
            payload = {"recipient_id": str(c_sel.currentData()), "body": body}
            self.runner.submit(
                lambda: self.api_client.create_message_thread(payload),
                lambda detail: (
                    dlg.submit_btn.setEnabled(True),
                    self.toast_cb("Message thread started.", "success"),
                    dlg.accept(),
                    self._on_thread_detail_loaded(detail),
                    self.refresh(),
                ),
                lambda e: (
                    dlg.submit_btn.setEnabled(True),
                    dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
                ),
            )

        dlg.submit_btn.clicked.connect(_do)
        dlg.exec()

    def _on_send_reply(self) -> None:
        if not self._active_thread_id:
            return
        body = self.reply_input.text().strip()
        if not body:
            return
        tid = self._active_thread_id
        self.send_reply_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.reply_message_thread(tid, body),
            lambda _: (
                self.send_reply_btn.setEnabled(True),
                self.reply_input.clear(),
                self.toast_cb("Reply sent.", "success"),
                self._load_thread_detail(tid),
                self.refresh(),
            ),
            lambda e: (
                self.send_reply_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )

    def _on_mark_thread_read(self) -> None:
        if not self._active_thread_id:
            return
        tid = self._active_thread_id
        self.runner.submit(
            lambda: self.api_client.mark_message_thread_read(tid),
            lambda r: (
                self.toast_cb(f"Marked {r.get('marked_count', 0)} message(s) read.", "info"),
                self.refresh(),
            ),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_send_broadcast(self) -> None:
        self.error_banner.clear()
        title = self.b_title.text().strip()
        body = self.b_body.toPlainText().strip()
        scope = str(self.b_scope.currentData() or "")
        if len(title) < 2:
            self.error_banner.show_error("Enter a notification title (at least 2 chars).", False)
            return
        payload: dict[str, Any] = {"target_scope": scope, "title": title, "body": body}
        if scope == "role":
            payload["target_role"] = self.b_target.currentData()
        elif scope == "course":
            cid = self.b_target.currentData()
            if not cid:
                self.error_banner.show_error("Select a target course.", False)
                return
            payload["target_course_id"] = cid
        self.b_send_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.broadcast_notification(payload),
            lambda r: (
                self.b_send_btn.setEnabled(True),
                self.b_title.clear(),
                self.b_body.clear(),
                self.toast_cb(str(r.get("message", "Broadcast sent.")), "success"),
                self.refresh(),
            ),
            lambda e: (
                self.b_send_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )
