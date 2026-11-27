"""Enhanced Server Control Center: detached process, DB location, health, clients, backups, and live logs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import (
    CampusBadge,
    CampusButton,
    CampusCard,
    CampusConfirmDialog,
    CampusEmptyState,
    CampusErrorBanner,
    CampusField,
    CampusInput,
    CampusLoadingState,
    CampusSeparator,
    CampusTable,
)
from app.config import DesktopConfig
from app.server_host.manager import ServerHostManager, list_lan_ipv4_addresses
from app.state import SessionState


class ServerControlView(QWidget):
    """Manages detached FastAPI LAN hosting, telemetry, DB backups, connected clients, and logs."""

    server_state_changed = Signal()

    def __init__(
        self,
        config: DesktopConfig,
        manager: ServerHostManager,
        api_client: BackendApiClient,
        session: SessionState,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.manager = manager
        self.api_client = api_client
        self.session = session
        self.runner = runner
        self.toast_cb = toast_cb

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(14)

        head = QHBoxLayout()
        tc = QVBoxLayout()
        tc.setSpacing(2)
        title = QLabel("Server Control Center")
        title.setProperty("role", "title")
        subtitle = QLabel(
            "Launch, configure, and monitor the independent FastAPI + SQLite LAN server. "
            "Closing this desktop window never terminates a running detached backend."
        )
        subtitle.setProperty("role", "muted")
        subtitle.setWordWrap(True)
        tc.addWidget(title)
        tc.addWidget(subtitle)
        head.addLayout(tc, 1)
        self.status_badge = CampusBadge("Stopped", tone="neutral")
        head.addWidget(self.status_badge)
        root.addLayout(head)

        self.error_banner = CampusErrorBanner()
        self.error_banner.retry_button.clicked.connect(self.refresh_status)
        root.addWidget(self.error_banner)

        self.tabs = QTabWidget()
        self.tabs.setProperty("data-slot", "tabs")

        # --- Tab 1: Host & Configuration ---
        host_tab = QWidget()
        hl = QVBoxLayout(host_tab)
        hl.setSpacing(12)

        cfg_card = CampusCard()
        self.bind_combo = QComboBox()
        self.bind_combo.setProperty("data-slot", "select")
        self.bind_combo.addItem("0.0.0.0 (All LAN Interfaces)", "0.0.0.0")
        self.bind_combo.addItem("127.0.0.1 (Localhost Only)", "127.0.0.1")
        for ip in list_lan_ipv4_addresses():
            self.bind_combo.addItem(f"{ip} (LAN Interface)", ip)
        idx = self.bind_combo.findData(config.server_bind_host)
        if idx >= 0:
            self.bind_combo.setCurrentIndex(idx)

        cfg_card.body_layout.addWidget(
            CampusField(
                "Bind Interface",
                control=self.bind_combo,
                description="Use 0.0.0.0 or a specific LAN IPv4 interface so Android devices can reach this host.",
            )
        )

        self.port_input = CampusInput()
        self.port_input.setText(str(config.server_port))
        self.port_field = CampusField("TCP Port", control=self.port_input)
        cfg_card.body_layout.addWidget(self.port_field)

        self.env_combo = QComboBox()
        self.env_combo.setProperty("data-slot", "select")
        self.env_combo.addItem("Production (Recommended)", "production")
        self.env_combo.addItem("Demo (Isolated Showcase)", "demo")
        self.env_combo.addItem("Development", "development")
        env_idx = self.env_combo.findData(config.server_env)
        if env_idx >= 0:
            self.env_combo.setCurrentIndex(env_idx)
        cfg_card.body_layout.addWidget(
            CampusField(
                "Runtime Mode",
                control=self.env_combo,
                description="Production enforces strict secret & ACL hardening and generates server.env automatically.",
            )
        )

        dir_row = QHBoxLayout()
        dir_row.setSpacing(8)
        self.data_dir_input = CampusInput(placeholder="Database & logs directory")
        self.data_dir_input.setText(config.server_data_dir)
        self.browse_dir_btn = CampusButton("Browse...", variant="default")
        self.browse_dir_btn.clicked.connect(self._on_browse_dir)
        dir_row.addWidget(self.data_dir_input, 1)
        dir_row.addWidget(self.browse_dir_btn)
        dir_holder = QWidget()
        dl = QVBoxLayout(dir_holder)
        dl.setContentsMargins(0, 0, 0, 0)
        dl.addLayout(dir_row)
        cfg_card.body_layout.addWidget(
            CampusField(
                "Database & Storage Location",
                control=dir_holder,
                description="Folder holding campus_one.db, WAL files, backups/, and logs/.",
            )
        )

        self.lan_url_label = QLabel("")
        self.lan_url_label.setProperty("role", "mono")
        self.lan_url_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        cfg_card.body_layout.addWidget(CampusField("Android LAN Connection URL(s)", control=self.lan_url_label))

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.init_db_btn = CampusButton("Initialize / Migrate DB", variant="default")
        self.start_btn = CampusButton("Start Detached Server", variant="solid")
        self.stop_btn = CampusButton("Stop Server", variant="destructive")
        self.refresh_btn = CampusButton("Check Health & Status", variant="default")
        self.init_db_btn.clicked.connect(self._on_init_db)
        self.start_btn.clicked.connect(self._on_start)
        self.stop_btn.clicked.connect(self._on_stop)
        self.refresh_btn.clicked.connect(self.refresh_status)
        btn_row.addWidget(self.init_db_btn)
        btn_row.addWidget(self.start_btn)
        btn_row.addWidget(self.stop_btn)
        btn_row.addWidget(self.refresh_btn)
        btn_row.addStretch(1)
        cfg_card.body_layout.addLayout(btn_row)
        hl.addWidget(cfg_card)

        health_card = CampusCard()
        hh = QLabel("Live Health & SQLite Status")
        hh.setProperty("role", "heading")
        health_card.body_layout.addWidget(hh)
        health_card.body_layout.addWidget(CampusSeparator())
        grid = QGridLayout()
        grid.setSpacing(8)
        self.kv_status = self._kv(grid, 0, "API Health", "Not checked")
        self.kv_uptime = self._kv(grid, 1, "Uptime", "—")
        self.kv_wal = self._kv(grid, 2, "Journal / FK", "—")
        self.kv_rev = self._kv(grid, 3, "Schema / Size", "—")
        health_card.body_layout.addLayout(grid)
        hl.addWidget(health_card)
        hl.addStretch(1)
        self.tabs.addTab(host_tab, "Host & Health")

        # --- Tab 2: Connected Clients & Database Ops (Super Admin) ---
        ops_tab = QWidget()
        ol = QVBoxLayout(ops_tab)
        ol.setSpacing(12)
        db_ops_row = QHBoxLayout()
        db_ops_row.setSpacing(8)
        self.integrity_btn = CampusButton("Run Integrity Check", variant="default")
        self.checkpoint_btn = CampusButton("WAL Checkpoint", variant="default")
        self.backup_btn = CampusButton("Create Online Backup", variant="solid")
        self.verify_backup_btn = CampusButton("Verify Selected Backup", variant="default")
        self.verify_backup_btn.setEnabled(False)
        self.restore_backup_btn = CampusButton("Restore Selected Backup", variant="destructive")
        self.restore_backup_btn.setEnabled(False)
        self.refresh_ops_btn = CampusButton("Refresh Telemetry", variant="default")
        self.integrity_btn.clicked.connect(self._on_integrity)
        self.checkpoint_btn.clicked.connect(self._on_checkpoint)
        self.backup_btn.clicked.connect(self._on_backup)
        self.verify_backup_btn.clicked.connect(self._on_verify_backup)
        self.restore_backup_btn.clicked.connect(self._on_restore_backup)
        self.refresh_ops_btn.clicked.connect(self.refresh_ops)
        for b in (
            self.integrity_btn,
            self.checkpoint_btn,
            self.backup_btn,
            self.verify_backup_btn,
            self.restore_backup_btn,
            self.refresh_ops_btn,
        ):
            db_ops_row.addWidget(b)
        db_ops_row.addStretch(1)
        ol.addLayout(db_ops_row)

        self.ops_loading = CampusLoadingState("Loading connected LAN clients and backups...")
        self.ops_loading.setVisible(False)
        ol.addWidget(self.ops_loading)

        ol.addWidget(QLabel("Connected LAN Clients"))
        self.clients_empty = CampusEmptyState("No active LAN client records", "Desktop and Android devices appear after login.")
        self.clients_empty.setVisible(False)
        ol.addWidget(self.clients_empty)
        self.clients_table = CampusTable(["Device ID", "Platform", "Version", "IP Address", "Online", "Last Seen"])
        ol.addWidget(self.clients_table, 1)

        ol.addWidget(QLabel("SQLite Online Backups"))
        self.backups_empty = CampusEmptyState(
            "No backups created yet",
            "Click 'Create Online Backup' above to create a verified snapshot.",
        )
        self.backups_empty.setVisible(False)
        ol.addWidget(self.backups_empty)
        self.backups_table = CampusTable(["Filename", "Size (KB)", "SHA-256", "Status", "Created"])
        self.backups_table.itemSelectionChanged.connect(self._sync_backup_buttons)
        ol.addWidget(self.backups_table, 1)
        self.tabs.addTab(ops_tab, "Clients & Backups")

        # --- Tab 3: Server Logs ---
        logs_tab = QWidget()
        ll = QVBoxLayout(logs_tab)
        ll.setSpacing(10)
        lb = QHBoxLayout()
        self.reload_logs_btn = CampusButton("Refresh Server Logs", variant="default")
        self.reload_logs_btn.clicked.connect(self.refresh_logs)
        lb.addWidget(self.reload_logs_btn)
        lb.addStretch(1)
        ll.addLayout(lb)
        self.logs_viewer = QPlainTextEdit()
        self.logs_viewer.setProperty("role", "log-viewer")
        self.logs_viewer.setReadOnly(True)
        ll.addWidget(self.logs_viewer, 1)
        self.tabs.addTab(logs_tab, "Server Logs")

        root.addWidget(self.tabs, 1)
        self.refresh_status()

    @staticmethod
    def _kv(grid: QGridLayout, row: int, key: str, val: str) -> QLabel:
        k = QLabel(key)
        k.setProperty("role", "muted")
        v = QLabel(val)
        v.setProperty("role", "mono")
        grid.addWidget(k, row, 0)
        grid.addWidget(v, row, 1, Qt.AlignmentFlag.AlignRight)
        return v

    def _on_browse_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Select Server Data Directory", self.data_dir_input.text().strip())
        if chosen:
            self.data_dir_input.setText(chosen)
            self.config.server_data_dir = chosen
            self.config.save()
            self.manager.set_data_dir(Path(chosen))
            self.refresh_status()

    def _update_lan_urls(self, port: int) -> None:
        ips = list_lan_ipv4_addresses()
        tls = self.manager.read_tls_config()
        scheme = "https" if tls["enabled"] else "http"
        urls = "  |  ".join(f"{scheme}://{ip}:{port}" for ip in ips) if ips else f"{scheme}://<host-lan-ip>:{port}"
        self.lan_url_label.setText(urls)

    def refresh_logs(self) -> None:
        self.logs_viewer.setPlainText(self.manager.read_recent_logs(250))

    def refresh_status(self) -> None:
        self.manager.set_data_dir(Path(self.data_dir_input.text().strip() or self.config.server_data_dir))
        pid = self.manager.get_pid()
        running = pid is not None
        port_text = self.port_input.text().strip()
        port = int(port_text) if port_text.isdigit() else self.config.server_port
        self._update_lan_urls(port)

        if running:
            self.status_badge.set_tone(f"Running (PID {pid})", "success")
            self.start_btn.setEnabled(False)
            self.stop_btn.setEnabled(True)
        else:
            self.status_badge.set_tone("Stopped", "neutral")
            self.start_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)

        self.tabs.setTabVisible(1, self.session.is_super_admin)
        self.refresh_logs()
        self._probe_health_async()
        if self.session.is_super_admin:
            self.refresh_ops()

    def _probe_health_async(self) -> None:
        is_super = self.session.is_super_admin

        def _do():
            h = self.api_client.get_health()
            db = self.api_client.get_database_status() if is_super else None
            return h, db

        def _ok(res: tuple[dict[str, Any], dict[str, Any] | None]) -> None:
            h, db = res
            self.kv_status.setText(f"{h.get('status', '?').upper()} ({h.get('environment', '')})")
            self.kv_uptime.setText(f"{float(h.get('uptime_seconds', 0)):.1f}s")
            summary = db if db is not None else dict(h.get("database") or {})
            self.kv_wal.setText(
                f"{str(summary.get('journal_mode', '?')).upper()} / FK={'ON' if summary.get('foreign_keys') else 'OFF'}"
            )
            if db is not None:
                kb = int(db.get("database_size_bytes", 0)) / 1024.0
                self.kv_rev.setText(
                    f"{db.get('schema_revision') or '?'} · {db.get('tables_count', 0)} tables · {kb:.1f} KB"
                )
            else:
                self.kv_rev.setText(
                    f"{summary.get('schema_revision') or '?'} · {summary.get('tables_count', 0)} tables (Super Admin for size)"
                )

        def _err(_exc: Exception) -> None:
            self.kv_status.setText("Unreachable")
            self.kv_uptime.setText("—")
            self.kv_wal.setText("—")
            self.kv_rev.setText("—")

        self.runner.submit(_do, _ok, _err)

    def _sync_backup_buttons(self) -> None:
        has_sel = self.backups_table.selected_row_data() is not None
        self.verify_backup_btn.setEnabled(has_sel)
        self.restore_backup_btn.setEnabled(has_sel)

    def refresh_ops(self) -> None:
        if not self.session.is_super_admin:
            return
        self.ops_loading.setVisible(True)

        def _fetch():
            return self.api_client.list_connected_clients(), self.api_client.list_backups()

        def _ok(res: tuple[list[dict[str, Any]], list[dict[str, Any]]]) -> None:
            self.ops_loading.setVisible(False)
            clients, backups = res
            if not clients:
                self.clients_empty.setVisible(True)
                self.clients_table.set_rows(["Device ID", "Platform", "Version", "IP Address", "Online", "Last Seen"], [], [])
            else:
                self.clients_empty.setVisible(False)
                self.clients_table.set_rows(
                    ["Device ID", "Platform", "Version", "IP Address", "Online", "Last Seen"],
                    [
                        [
                            str(c.get("device_id", "")),
                            str(c.get("platform", "")),
                            str(c.get("app_version", "")),
                            str(c.get("ip_address") or "—"),
                            "Online" if c.get("is_online") else "Offline",
                            str(c.get("last_seen_at", ""))[:19].replace("T", " "),
                        ]
                        for c in clients
                    ],
                    clients,
                )

            if not backups:
                self.backups_empty.setVisible(True)
                self.backups_table.set_rows(["Filename", "Size (KB)", "SHA-256", "Status", "Created"], [], [])
            else:
                self.backups_empty.setVisible(False)
                self.backups_table.set_rows(
                    ["Filename", "Size (KB)", "SHA-256", "Status", "Created"],
                    [
                        [
                            str(b.get("filename", "")),
                            f"{int(b.get('size_bytes', 0)) / 1024.0:.1f}",
                            str(b.get("sha256_hex", ""))[:16] + "...",
                            str(b.get("status", "")),
                            str(b.get("created_at", ""))[:19].replace("T", " "),
                        ]
                        for b in backups
                    ],
                    backups,
                )
            self._sync_backup_buttons()

        def _err(exc: Exception) -> None:
            self.ops_loading.setVisible(False)
            self.error_banner.show_error(exc.message if isinstance(exc, ApiError) else str(exc), show_retry=True)

        self.runner.submit(_fetch, _ok, _err)

    def _on_init_db(self) -> None:
        self.error_banner.clear()
        data_dir = self.data_dir_input.text().strip() or self.config.server_data_dir
        server_env = str(self.env_combo.currentData())
        self.config.server_data_dir = data_dir
        self.config.server_env = (
            "production" if server_env == "production" else ("demo" if server_env == "demo" else "development")
        )
        self.config.save()
        self.manager.set_data_dir(Path(data_dir))
        self.init_db_btn.setEnabled(False)

        def _ok(res: dict[str, Any]) -> None:
            self.init_db_btn.setEnabled(True)
            rev = res.get("schema_revision") or "head"
            self.toast_cb(f"Database initialized & migrated (rev {rev}).", "success")
            self.refresh_status()

        def _err(exc: Exception) -> None:
            self.init_db_btn.setEnabled(True)
            self.error_banner.show_error(str(exc), show_retry=False)
            self.toast_cb("Database initialization failed.", "error")

        self.runner.submit(lambda: self.manager.init_database(env_name=server_env), _ok, _err)

    def _on_start(self) -> None:
        self.error_banner.clear()
        port_str = self.port_input.text().strip()
        if not port_str.isdigit() or not (1 <= int(port_str) <= 65535):
            self.port_field.set_error("Enter a valid TCP port between 1 and 65535.")
            return
        self.port_field.set_error(None)
        port = int(port_str)
        bind_host = str(self.bind_combo.currentData())
        data_dir = self.data_dir_input.text().strip() or self.config.server_data_dir
        server_env = str(self.env_combo.currentData())

        self.manager.set_data_dir(Path(data_dir))
        tls = self.manager.read_tls_config()
        scheme = "https" if tls["enabled"] else "http"

        self.config.server_bind_host = bind_host
        self.config.server_port = port
        self.config.server_data_dir = data_dir
        self.config.server_env = (
            "production" if server_env == "production" else ("demo" if server_env == "demo" else "development")
        )
        self.config.backend_url = f"{scheme}://127.0.0.1:{port}"
        if tls["enabled"] and tls["ca_certfile"]:
            self.config.ca_cert_path = tls["ca_certfile"]
            self.api_client.ca_cert_path = tls["ca_certfile"]
        self.config.save()

        self.start_btn.setEnabled(False)
        self.status_badge.set_tone("Starting...", "info")

        self.runner.submit(
            lambda: self.manager.start(bind_host=bind_host, port=port, env_name=server_env),
            lambda pid: (
                self.refresh_status(),
                self.toast_cb(f"Detached backend started (PID {pid}).", "success"),
                self.server_state_changed.emit(),
            ),
            lambda e: (
                self.refresh_status(),
                self.error_banner.show_error(str(e), show_retry=False),
                self.toast_cb("Failed to start backend server.", "error"),
            ),
        )

    def _on_stop(self) -> None:
        self.error_banner.clear()
        self.stop_btn.setEnabled(False)
        self.runner.submit(
            self.manager.stop,
            lambda stopped: (
                self.refresh_status(),
                self.toast_cb("Backend server stopped." if stopped else "Backend was not running.", "info"),
                self.server_state_changed.emit(),
            ),
            lambda e: (self.refresh_status(), self.error_banner.show_error(str(e), show_retry=False)),
        )

    def _on_integrity(self) -> None:
        self.runner.submit(
            self.api_client.run_integrity_check,
            lambda r: self.toast_cb(
                f"Integrity: {r.get('integrity_check')} (FK violations: {r.get('foreign_key_violations')})",
                "success" if r.get("ok") else "error",
            ),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_checkpoint(self) -> None:
        self.runner.submit(
            self.api_client.run_wal_checkpoint,
            lambda r: self.toast_cb(f"WAL checkpointed {r.get('checkpointed_frames', 0)} frames.", "success"),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_backup(self) -> None:
        self.runner.submit(
            self.api_client.create_backup,
            lambda b: (self.toast_cb(f"Backup created: {b.get('filename')}", "success"), self.refresh_ops()),
            lambda e: self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
        )

    def _on_verify_backup(self) -> None:
        row = self.backups_table.selected_row_data()
        if not row:
            return
        self.verify_backup_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.verify_backup(str(row["id"])),
            lambda b: (
                self.toast_cb(f"Backup verified OK: {b.get('filename')}", "success"),
                self.refresh_ops(),
            ),
            lambda e: (
                self._sync_backup_buttons(),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )

    def _on_restore_backup(self) -> None:
        row = self.backups_table.selected_row_data()
        if not row:
            return
        fname = str(row.get("filename", ""))
        if not CampusConfirmDialog.ask(
            "Restore SQLite Backup",
            f"Restore database from '{fname}'?\n\n"
            "An automatic pre-restore safety backup will be created before overwriting live state.",
            confirm_text="Restore Database",
            destructive=True,
            parent=self,
        ):
            return
        self.restore_backup_btn.setEnabled(False)
        self.runner.submit(
            lambda: self.api_client.restore_backup(str(row["id"])),
            lambda res: (
                self.toast_cb(str(res.get("message", "Database restored.")), "success"),
                self.refresh_status(),
            ),
            lambda e: (
                self._sync_backup_buttons(),
                self.error_banner.show_error(e.message if isinstance(e, ApiError) else str(e), False),
            ),
        )
