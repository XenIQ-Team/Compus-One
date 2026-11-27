"""Desktop client settings and Backend institutional/operational settings editor."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QTabWidget, QVBoxLayout, QWidget

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import (
    CampusButton,
    CampusCard,
    CampusDialog,
    CampusEmptyState,
    CampusErrorBanner,
    CampusField,
    CampusInput,
    CampusLoadingState,
    CampusSeparator,
    CampusSwitch,
    CampusTable,
    CampusTextarea,
)
from app.config import DesktopConfig, validate_backend_url
from app.server_host.discovery import discover_lan_servers
from app.state import SessionState


class SettingsView(QWidget):
    """Client connection/theme preferences + Backend system_settings administration."""

    config_updated = Signal(object)
    server_url_changed = Signal(str)
    theme_toggled = Signal(str)

    def __init__(
        self,
        config: DesktopConfig,
        api_client: BackendApiClient,
        session: SessionState,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.api_client = api_client
        self.session = session
        self.runner = runner
        self.toast_cb = toast_cb

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        title = QLabel("Settings & System Configuration")
        title.setProperty("role", "title")
        subtitle = QLabel("Configure LAN endpoint, appearance theme, and institutional backend policies.")
        subtitle.setProperty("role", "muted")
        root.addWidget(title)
        root.addWidget(subtitle)

        self.error_banner = CampusErrorBanner()
        root.addWidget(self.error_banner)

        self.tabs = QTabWidget()
        self.tabs.setProperty("data-slot", "tabs")

        # --- Tab 1: Client Config ---
        client_tab = QWidget()
        cl = QVBoxLayout(client_tab)
        card = CampusCard()
        self.url_input = CampusInput(placeholder="https://192.168.1.50:8000")
        self.url_input.setText(config.backend_url)
        self.url_field = CampusField(
            "Backend Server URL",
            control=self.url_input,
            description="Localhost for host workstation or https://<server-lan-ip>:<port> for remote staff.",
        )
        card.body_layout.addWidget(self.url_field)

        ca_row = QHBoxLayout()
        ca_row.setSpacing(8)
        self.ca_input = CampusInput(placeholder="Optional path to campus_root_ca.crt (for offline LAN HTTPS)")
        self.ca_input.setText(config.ca_cert_path)
        self.ca_browse_btn = CampusButton("Browse CA...", variant="default")
        self.ca_browse_btn.clicked.connect(self._on_browse_ca)
        ca_row.addWidget(self.ca_input, 1)
        ca_row.addWidget(self.ca_browse_btn)
        ca_holder = QWidget()
        ca_layout = QVBoxLayout(ca_holder)
        ca_layout.setContentsMargins(0, 0, 0, 0)
        ca_layout.addLayout(ca_row)
        self.ca_field = CampusField(
            "Institution Root CA Certificate (Optional)",
            control=ca_holder,
            description="PEM/CRT root CA certificate used to strictly verify offline LAN HTTPS without disabling TLS.",
        )
        card.body_layout.addWidget(self.ca_field)

        dev_lbl = QLabel(config.device_id)
        dev_lbl.setProperty("role", "mono")
        card.body_layout.addWidget(CampusField("Desktop Device ID", control=dev_lbl))
        card.body_layout.addWidget(CampusSeparator())

        theme_row = QHBoxLayout()
        theme_lbl_col = QVBoxLayout()
        t_lbl = QLabel("Dark Mode")
        t_lbl.setProperty("role", "field-label")
        t_desc = QLabel("Switch between Light (#FFFFFF) and Dark (#0A0A0A) ui-sdk surfaces.")
        t_desc.setProperty("role", "muted")
        theme_lbl_col.addWidget(t_lbl)
        theme_lbl_col.addWidget(t_desc)
        theme_row.addLayout(theme_lbl_col, 1)

        self.dark_switch = CampusSwitch(checked=(config.theme_mode == "dark"))
        self.dark_switch.toggled.connect(self._on_theme_switch)
        theme_row.addWidget(self.dark_switch)
        card.body_layout.addLayout(theme_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.discover_btn = CampusButton("Discover on LAN", variant="default")
        self.test_btn = CampusButton("Test Connection", variant="default")
        self.save_btn = CampusButton("Save Settings", variant="solid")
        self.discover_btn.clicked.connect(self._on_discover_lan)
        self.test_btn.clicked.connect(self._on_test)
        self.save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(self.discover_btn)
        btn_row.addWidget(self.test_btn)
        btn_row.addWidget(self.save_btn)
        btn_row.addStretch(1)
        card.body_layout.addLayout(btn_row)
        self.discovery_lbl = QLabel("")
        self.discovery_lbl.setProperty("role", "mono")
        self.discovery_lbl.setWordWrap(True)
        card.body_layout.addWidget(self.discovery_lbl)
        cl.addWidget(card)
        cl.addStretch(1)
        self.tabs.addTab(client_tab, "Client Preferences")

        # --- Tab 2: Institutional / Operational Settings ---
        sys_tab = QWidget()
        sl = QVBoxLayout(sys_tab)
        sb = QHBoxLayout()
        self.sys_refresh_btn = CampusButton("Refresh Settings", variant="default")
        self.sys_refresh_btn.clicked.connect(self.refresh_system_settings)
        self.sys_edit_btn = CampusButton("Edit Selected Setting", variant="solid")
        self.sys_edit_btn.setEnabled(False)
        self.sys_edit_btn.clicked.connect(self._on_edit_setting)
        sb.addWidget(self.sys_refresh_btn)
        sb.addWidget(self.sys_edit_btn)
        sb.addStretch(1)
        sl.addLayout(sb)
        self.sys_loading = CampusLoadingState("Loading backend settings...")
        self.sys_loading.setVisible(False)
        sl.addWidget(self.sys_loading)
        self.sys_empty = CampusEmptyState("No backend policies visible", "Operational settings appear here once loaded.")
        self.sys_empty.setVisible(False)
        sl.addWidget(self.sys_empty)
        self.sys_table = CampusTable(["Key", "Scope", "Value", "Description", "Updated"])
        self.sys_table.itemSelectionChanged.connect(
            lambda: self.sys_edit_btn.setEnabled(self.sys_table.selected_row_data() is not None)
        )
        self.sys_table.row_activated.connect(lambda _: self._on_edit_setting())
        sl.addWidget(self.sys_table, 1)
        self.tabs.addTab(sys_tab, "Backend Policies")

        root.addWidget(self.tabs, 1)
        self.refresh()

    def refresh(self) -> None:
        can_sys = self.session.is_authenticated and self.session.is_admin_or_above
        self.tabs.setTabVisible(1, can_sys)
        if can_sys:
            self.refresh_system_settings()

    def refresh_system_settings(self) -> None:
        if not self.session.is_authenticated or not self.session.is_admin_or_above:
            return
        self.error_banner.clear()
        self.sys_loading.setVisible(True)
        self.runner.submit(
            self.api_client.list_settings,
            self._on_sys_loaded,
            lambda e: (
                self.sys_loading.setVisible(False),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )

    def _on_sys_loaded(self, rows: list[dict[str, Any]]) -> None:
        self.sys_loading.setVisible(False)
        self.sys_empty.setVisible(not rows)
        self.sys_table.set_rows(
            ["Key", "Scope", "Value", "Description", "Updated"],
            [
                [
                    str(r.get("key", "")),
                    str(r.get("scope", "")),
                    json.dumps(r.get("value")),
                    str(r.get("description", "")),
                    str(r.get("updated_at", ""))[:19].replace("T", " "),
                ]
                for r in rows
            ],
            rows,
        )

    def _on_edit_setting(self) -> None:
        row = self.sys_table.selected_row_data()
        if not row:
            return
        dlg = CampusDialog(
            title=f"Edit Setting — {row.get('key')}",
            subtitle=f"Scope: {row.get('scope')}",
            submit_text="Save Setting",
            parent=self,
        )
        val_in = CampusTextarea()
        val_in.setPlainText(json.dumps(row.get("value")))
        desc_in = CampusInput()
        desc_in.setText(str(row.get("description", "")))
        dlg.body_layout.addWidget(CampusField("JSON Value (e.g. true, 10, \"University Name\")", control=val_in))
        dlg.body_layout.addWidget(CampusField("Description", control=desc_in))
        dlg.submit_btn.clicked.disconnect()

        def _do():
            try:
                parsed = json.loads(val_in.toPlainText().strip())
            except json.JSONDecodeError as exc:
                dlg.error_banner.show_error(f"Invalid JSON value: {exc}", False)
                return
            payload = {"value": parsed, "description": desc_in.text().strip()}
            dlg.submit_btn.setEnabled(False)
            self.runner.submit(
                lambda: self.api_client.update_setting(str(row["key"]), payload),
                lambda _: (
                    dlg.submit_btn.setEnabled(True),
                    self.toast_cb("Setting updated.", "success"),
                    dlg.accept(),
                    self.refresh_system_settings(),
                ),
                lambda e: (
                    dlg.submit_btn.setEnabled(True),
                    dlg.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
                ),
            )

        dlg.submit_btn.clicked.connect(_do)
        dlg.exec()

    def _on_theme_switch(self, checked: bool) -> None:
        mode = "dark" if checked else "light"
        self.config.theme_mode = mode
        self.config.save()
        self.theme_toggled.emit(mode)

    def _on_browse_ca(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            "Select Institutional Root CA Certificate",
            self.ca_input.text().strip() or self.config.server_data_dir,
            "Certificates (*.crt *.pem *.cer);;All files (*.*)",
        )
        if chosen:
            self.ca_input.setText(chosen)
            self.ca_field.set_error(None)

    def _validate_ca_path(self) -> str | None:
        raw_ca = self.ca_input.text().strip()
        if not raw_ca:
            self.ca_field.set_error(None)
            return ""
        p = Path(raw_ca).expanduser()
        if not p.is_file():
            self.ca_field.set_error(f"CA certificate file not found: {p}")
            return None
        self.ca_field.set_error(None)
        return str(p)

    def _validate_url(self) -> str | None:
        raw = self.url_input.text().strip()
        try:
            url = validate_backend_url(raw)
        except ValueError as exc:
            self.url_field.set_error(str(exc))
            return None
        self.url_field.set_error(None)
        return url

    def _on_discover_lan(self) -> None:
        self.error_banner.clear()
        self.discover_btn.setEnabled(False)
        self.discovery_lbl.setText("Scanning university LAN (UDP port 41234)...")
        self.runner.submit(
            discover_lan_servers,
            self._on_discover_finished,
            lambda e: (
                self.discover_btn.setEnabled(True),
                self.discovery_lbl.setText(""),
                self.error_banner.show_error(str(e), False),
            ),
        )

    def _on_discover_finished(self, servers: list[dict[str, Any]]) -> None:
        self.discover_btn.setEnabled(True)
        if not servers:
            self.discovery_lbl.setText("No CAMPUS ONE server advertisements detected on LAN.")
            return
        first = servers[0]
        primary = str(first.get("primary_url", ""))
        if primary:
            self.url_input.setText(primary)
        summary = ", ".join(f"{s.get('institution_name')} @ {s.get('primary_url')}" for s in servers)
        self.discovery_lbl.setText(f"Discovered: {summary}")
        self.toast_cb(f"Found {len(servers)} CAMPUS ONE server(s) on LAN.", "success")

    def _on_test(self) -> None:
        url = self._validate_url()
        ca_path = self._validate_ca_path()
        if not url or ca_path is None:
            return
        self.error_banner.clear()
        self.test_btn.setEnabled(False)
        probe_client = BackendApiClient(url, self.config.device_id, ca_cert_path=ca_path or None)
        self.runner.submit(
            probe_client.get_health,
            lambda h: (
                self.test_btn.setEnabled(True),
                self.toast_cb(f"Connected to {h.get('service')} ({h.get('status')}).", "success"),
            ),
            lambda e: (
                self.test_btn.setEnabled(True),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
                self.toast_cb("Connection probe failed.", "error"),
            ),
        )

    def _on_save(self) -> None:
        url = self._validate_url()
        ca_path = self._validate_ca_path()
        if not url or ca_path is None:
            return
        changed = url != self.config.backend_url
        if changed:
            self.server_url_changed.emit(url)
        self.config.backend_url = url
        self.config.ca_cert_path = ca_path
        self.config.save()
        self.api_client.base_url = url
        self.api_client.ca_cert_path = ca_path
        self.config_updated.emit(self.config)
        self.toast_cb("Desktop configuration saved.", "success")
