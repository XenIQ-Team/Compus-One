"""Authentication & First-Time Super Admin Bootstrap view."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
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
    CampusErrorBanner,
    CampusField,
    CampusInput,
    CampusLoadingState,
    CampusSeparator,
)
from app.config import DesktopConfig
from app.theme.icons import load_svg_icon


class _DemoEnvironmentRefusedError(Exception):
    """Raised when live backend verification confirms environment is not 'demo'."""

    def __init__(self, env_name: str, message: str) -> None:
        super().__init__(message)
        self.env_name = env_name


class LoginView(QWidget):
    """Centered Vercel ui-sdk sign-in and first-time Super Admin bootstrap console."""

    DEMO_ENVIRONMENT = "demo"
    DEMO_ADMIN_IDENTIFIER = "ADM-DEMO-01"
    DEMO_ADMIN_PASSWORD = "DemoRegistrar!2026"

    authenticated = Signal(dict)
    open_server_requested = Signal()
    open_settings_requested = Signal()

    def __init__(
        self,
        config: DesktopConfig,
        api_client: BackendApiClient,
        runner: AsyncTaskRunner,
        toast_cb,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.api_client = api_client
        self.runner = runner
        self.toast_cb = toast_cb
        self._icon_color = "#6B6B6B"
        self._backend_env: str | None = None
        self._setup_completed = False
        self._auth_in_progress = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 24, 24, 24)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        holder = QWidget()
        holder_layout = QVBoxLayout(holder)
        holder_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = CampusCard()
        card.setMaximumWidth(500)
        card.setMinimumWidth(420)

        head = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("CAMPUS ONE")
        title.setProperty("role", "title")
        subtitle = QLabel("Institutional Management & LAN Administration Console")
        subtitle.setProperty("role", "muted")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        head.addLayout(title_col, 1)
        self.conn_badge = CampusBadge("Probing...", tone="neutral")
        head.addWidget(self.conn_badge)
        card.body_layout.addLayout(head)

        self.endpoint_lbl = QLabel(config.backend_url)
        self.endpoint_lbl.setProperty("role", "mono")
        card.body_layout.addWidget(self.endpoint_lbl)
        card.body_layout.addWidget(CampusSeparator())

        self.error_banner = CampusErrorBanner()
        self.error_banner.retry_button.clicked.connect(self.probe_backend)
        card.body_layout.addWidget(self.error_banner)

        self.loading = CampusLoadingState("Connecting to CAMPUS ONE backend...")
        self.loading.setVisible(False)
        card.body_layout.addWidget(self.loading)

        self.tabs = QTabWidget()
        self.tabs.setProperty("data-slot", "tabs")

        # --- Sign In Tab ---
        signin_tab = QWidget()
        si_layout = QVBoxLayout(signin_tab)
        si_layout.setSpacing(12)

        self.login_ident = CampusInput(placeholder="superadmin@campusone.local or SUP-001")
        self.login_ident_field = CampusField("Email or Institutional ID", control=self.login_ident)
        si_layout.addWidget(self.login_ident_field)

        pw_row = QHBoxLayout()
        pw_row.setSpacing(6)
        self.login_pw = CampusInput(placeholder="Enter password")
        self.login_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.login_pw.returnPressed.connect(self._on_login)
        self.pw_eye_btn = CampusButton("", variant="default")
        self.pw_eye_btn.setFixedWidth(36)
        self.pw_eye_btn.setToolTip("Show or hide password")
        self.pw_eye_btn.clicked.connect(self._toggle_pw_visibility)
        self._apply_eye_icon(False)
        pw_row.addWidget(self.login_pw, 1)
        pw_row.addWidget(self.pw_eye_btn)

        pw_holder = QWidget()
        pw_holder_l = QVBoxLayout(pw_holder)
        pw_holder_l.setContentsMargins(0, 0, 0, 0)
        pw_holder_l.addLayout(pw_row)
        self.login_pw_field = CampusField("Password", control=pw_holder)
        si_layout.addWidget(self.login_pw_field)

        self.signin_btn = CampusButton("Sign In", variant="solid")
        self.signin_btn.clicked.connect(self._on_login)
        si_layout.addWidget(self.signin_btn)

        # Secondary One-Click Demo Access (strictly gated to verified environment == "demo")
        self.demo_section = QWidget()
        demo_layout = QVBoxLayout(self.demo_section)
        demo_layout.setContentsMargins(0, 4, 0, 0)
        demo_layout.setSpacing(8)
        demo_layout.addWidget(CampusSeparator())
        demo_head = QHBoxLayout()
        demo_head.setSpacing(8)
        self.demo_badge = CampusBadge("Demo Access", tone="info")
        self.demo_hint_lbl = QLabel(f"Isolated demo server · {self.DEMO_ADMIN_IDENTIFIER}")
        self.demo_hint_lbl.setProperty("role", "muted")
        demo_head.addWidget(self.demo_badge)
        demo_head.addWidget(self.demo_hint_lbl, 1)
        demo_layout.addLayout(demo_head)
        self.demo_admin_btn = CampusButton("Continue as Demo Administrator", variant="default")
        self.demo_admin_btn.clicked.connect(self._on_demo_admin_login)
        demo_layout.addWidget(self.demo_admin_btn)
        self.demo_section.setVisible(False)
        si_layout.addWidget(self.demo_section)

        self.demo_status_lbl = QLabel("Verifying backend environment before enabling demo access...")
        self.demo_status_lbl.setProperty("role", "muted")
        self.demo_status_lbl.setWordWrap(True)
        si_layout.addWidget(self.demo_status_lbl)

        role_note = QLabel("Authorized for Super Administrators, Administrators, and Faculty.")
        role_note.setProperty("role", "muted")
        role_note.setWordWrap(True)
        si_layout.addWidget(role_note)
        si_layout.addStretch(1)
        self.tabs.addTab(signin_tab, "Sign In")

        # --- Initial Setup / Bootstrap Tab ---
        boot_tab = QWidget()
        bt_layout = QVBoxLayout(boot_tab)
        bt_layout.setSpacing(10)

        self.boot_inst_name = CampusInput(placeholder="CAMPUS ONE University")
        self.boot_full_name = CampusInput(placeholder="Dr. System Administrator")
        self.boot_inst_id = CampusInput(placeholder="SUP-001")
        self.boot_email = CampusInput(placeholder="superadmin@campusone.local")
        self.boot_staff_no = CampusInput(placeholder="STAFF-001")
        self.boot_office = CampusInput(placeholder="IT & Rectorate")
        self.boot_pw = CampusInput(placeholder="Min 8 chars, mixed case + digit")
        self.boot_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.boot_pw2 = CampusInput(placeholder="Repeat password")
        self.boot_pw2.setEchoMode(QLineEdit.EchoMode.Password)

        self.boot_inst_field = CampusField("Institution Name", control=self.boot_inst_name)
        self.boot_name_field = CampusField("Full Name", control=self.boot_full_name)
        self.boot_id_field = CampusField("Institutional ID", control=self.boot_inst_id)
        self.boot_email_field = CampusField("Email Address", control=self.boot_email)
        self.boot_staff_field = CampusField("Staff Number", control=self.boot_staff_no)
        self.boot_office_field = CampusField("Office Unit", control=self.boot_office)
        self.boot_pw_field = CampusField("Password", control=self.boot_pw)
        self.boot_pw2_field = CampusField("Confirm Password", control=self.boot_pw2)

        for f in (
            self.boot_inst_field,
            self.boot_name_field,
            self.boot_id_field,
            self.boot_email_field,
            self.boot_staff_field,
            self.boot_office_field,
            self.boot_pw_field,
            self.boot_pw2_field,
        ):
            bt_layout.addWidget(f)

        self.bootstrap_btn = CampusButton("Initialize Super Administrator", variant="solid")
        self.bootstrap_btn.clicked.connect(self._on_bootstrap)
        bt_layout.addWidget(self.bootstrap_btn)
        self.tabs.addTab(boot_tab, "Initial Setup")

        card.body_layout.addWidget(self.tabs)
        card.body_layout.addWidget(CampusSeparator())

        util_row = QHBoxLayout()
        util_row.setSpacing(8)
        self.server_btn = CampusButton("Server Control Center", variant="default")
        self.server_btn.clicked.connect(self.open_server_requested.emit)
        self.settings_btn = CampusButton("Connection Settings", variant="default")
        self.settings_btn.clicked.connect(self.open_settings_requested.emit)
        self.probe_btn = CampusButton("Retry Probe", variant="default")
        self.probe_btn.clicked.connect(self.probe_backend)
        util_row.addWidget(self.server_btn)
        util_row.addWidget(self.settings_btn)
        util_row.addStretch(1)
        util_row.addWidget(self.probe_btn)
        card.body_layout.addLayout(util_row)

        holder_layout.addWidget(card)
        scroll.setWidget(holder)
        outer.addWidget(scroll)

    def apply_theme_colors(self, muted_foreground_hex: str) -> None:
        self._icon_color = muted_foreground_hex
        visible = self.login_pw.echoMode() == QLineEdit.EchoMode.Normal
        self._apply_eye_icon(visible)

    def _apply_eye_icon(self, visible: bool) -> None:
        icon = load_svg_icon("eye-off" if visible else "eye", self._icon_color, size=14)
        if not icon.isNull():
            self.pw_eye_btn.setIcon(icon)
        else:
            self.pw_eye_btn.setText("Hide" if visible else "Show")

    def _toggle_pw_visibility(self) -> None:
        is_hidden = self.login_pw.echoMode() == QLineEdit.EchoMode.Password
        self.login_pw.setEchoMode(QLineEdit.EchoMode.Normal if is_hidden else QLineEdit.EchoMode.Password)
        self._apply_eye_icon(is_hidden)

    def _update_demo_login_ui(self) -> None:
        env = (self._backend_env or "").strip().lower()
        is_demo_ready = env == self.DEMO_ENVIRONMENT and self._setup_completed
        self.demo_section.setVisible(is_demo_ready)
        self.demo_admin_btn.setEnabled(is_demo_ready and not self._auth_in_progress)
        if is_demo_ready:
            self.demo_status_lbl.setVisible(False)
            self.demo_status_lbl.setText("")
            return
        self.demo_status_lbl.setVisible(True)
        if env == "production":
            self.demo_status_lbl.setText("Demo access is disabled when connected to a production backend.")
        elif env:
            self.demo_status_lbl.setText(
                f"Demo Login requires an isolated demo backend (detected: {env}; setup_completed={self._setup_completed})."
            )
        else:
            self.demo_status_lbl.setText("Demo Login unavailable: backend environment could not be verified.")

    def _set_auth_busy(self, busy: bool) -> None:
        self._auth_in_progress = busy
        self.loading.setVisible(busy)
        self.signin_btn.setEnabled(not busy)
        self.demo_admin_btn.setEnabled(
            (not busy) and (self._backend_env == self.DEMO_ENVIRONMENT) and self._setup_completed
        )

    def probe_backend(self) -> None:
        self.endpoint_lbl.setText(self.api_client.base_url)
        self.error_banner.clear()
        self.conn_badge.set_tone("Probing...", "info")
        self._backend_env = None
        self._setup_completed = False
        self._update_demo_login_ui()

        def _check() -> dict[str, Any]:
            health = self.api_client.get_health()
            info = self.api_client.get_info()
            return {"health": health, "info": info}

        def _ok(res: dict[str, Any]) -> None:
            health = res["health"]
            info = res["info"]
            health_env = str(health.get("environment") or "").strip().lower()
            info_env = str(info.get("environment") or "").strip().lower()
            env_name = info_env if (not health_env or health_env == info_env) else health_env
            setup_done = bool(info.get("setup_completed", True))
            self._backend_env = env_name or None
            self._setup_completed = setup_done
            if setup_done:
                if env_name == self.DEMO_ENVIRONMENT and health_env == self.DEMO_ENVIRONMENT:
                    self.conn_badge.set_tone("Demo Backend Online", "info")
                else:
                    self.conn_badge.set_tone("Backend Online", "success")
                self.tabs.setTabEnabled(1, False)
                self.tabs.setCurrentIndex(0)
            else:
                self.conn_badge.set_tone("Setup Required", "warning")
                self.tabs.setTabEnabled(1, True)
                self.tabs.setCurrentIndex(1)
            self._update_demo_login_ui()

        def _err(exc: Exception) -> None:
            self._backend_env = None
            self._setup_completed = False
            self._update_demo_login_ui()
            self.conn_badge.set_tone("Backend Offline", "destructive")
            msg = exc.message if isinstance(exc, ApiError) else str(exc)
            self.error_banner.show_error(
                f"{msg} Use 'Server Control Center' below to start the local backend.",
                show_retry=True,
            )

        self.runner.submit(_check, _ok, _err)

    def _finish_login_success(self, token_pair: dict[str, Any]) -> None:
        self._set_auth_busy(False)
        role = str(token_pair.get("user", {}).get("role", ""))
        if role == "student":
            self.runner.submit(self.api_client.logout, lambda _: None, lambda _: None)
            self.error_banner.show_error(
                "Student accounts sign in using the native CAMPUS ONE Android application.",
                show_retry=False,
            )
            return
        self.login_pw.clear()
        self.authenticated.emit(token_pair)

    def _on_login(self) -> None:
        if self._auth_in_progress:
            return
        self.error_banner.clear()
        ident = self.login_ident.text().strip()
        pw = self.login_pw.text()
        valid = True
        if not ident:
            self.login_ident_field.set_error("Institutional ID or email is required.")
            valid = False
        else:
            self.login_ident_field.set_error(None)
        if not pw:
            self.login_pw_field.set_error("Password is required.")
            valid = False
        else:
            self.login_pw_field.set_error(None)
        if not valid:
            return

        self._set_auth_busy(True)

        def _do() -> dict[str, Any]:
            return self.api_client.login(ident, pw)

        def _err(exc: Exception) -> None:
            self._set_auth_busy(False)
            msg = exc.message if isinstance(exc, ApiError) else str(exc)
            self.error_banner.show_error(msg, show_retry=False)
            self.toast_cb("Sign in failed.", "error")

        self.runner.submit(_do, self._finish_login_success, _err)

    def _on_demo_admin_login(self) -> None:
        if self._auth_in_progress:
            return
        self.error_banner.clear()
        self.login_ident_field.set_error(None)
        self.login_pw_field.set_error(None)
        self._set_auth_busy(True)

        def _do() -> dict[str, Any]:
            health = self.api_client.get_health()
            info = self.api_client.get_info()
            health_env = str(health.get("environment") or "").strip().lower()
            info_env = str(info.get("environment") or "").strip().lower()
            setup_done = bool(info.get("setup_completed", False))
            if health_env != self.DEMO_ENVIRONMENT or info_env != self.DEMO_ENVIRONMENT or not setup_done:
                detected = info_env or health_env or "unknown"
                raise _DemoEnvironmentRefusedError(
                    detected,
                    f"Demo Login is disabled for '{detected}' backends. Connect to an isolated CAMPUS ONE demo server.",
                )
            return self.api_client.login(self.DEMO_ADMIN_IDENTIFIER, self.DEMO_ADMIN_PASSWORD)

        def _ok(token_pair: dict[str, Any]) -> None:
            self.login_ident.setText(self.DEMO_ADMIN_IDENTIFIER)
            self._finish_login_success(token_pair)

        def _err(exc: Exception) -> None:
            if isinstance(exc, _DemoEnvironmentRefusedError):
                self._backend_env = exc.env_name
                self._set_auth_busy(False)
                self._update_demo_login_ui()
                self.error_banner.show_error(str(exc), show_retry=False)
                self.toast_cb("Demo Login blocked on non-demo backend.", "warning")
                return
            self._backend_env = None
            self._setup_completed = False
            self._set_auth_busy(False)
            self._update_demo_login_ui()
            msg = exc.message if isinstance(exc, ApiError) else str(exc)
            self.error_banner.show_error(f"Demo Login unavailable: {msg}", show_retry=True)
            self.toast_cb("Demo sign in failed.", "error")

        self.runner.submit(_do, _ok, _err)

    def _on_bootstrap(self) -> None:
        self.error_banner.clear()
        full_name = self.boot_full_name.text().strip()
        inst_id = self.boot_inst_id.text().strip() or "SUP-001"
        email = self.boot_email.text().strip()
        pw = self.boot_pw.text()
        pw2 = self.boot_pw2.text()

        ok = True
        if len(full_name) < 2:
            self.boot_name_field.set_error("Enter the Super Administrator full name.")
            ok = False
        else:
            self.boot_name_field.set_error(None)
        if "@" not in email:
            self.boot_email_field.set_error("Enter a valid institutional email.")
            ok = False
        else:
            self.boot_email_field.set_error(None)
        if len(pw) < 8:
            self.boot_pw_field.set_error("Password must be at least 8 characters.")
            ok = False
        else:
            self.boot_pw_field.set_error(None)
        if pw != pw2:
            self.boot_pw2_field.set_error("Passwords do not match.")
            ok = False
        else:
            self.boot_pw2_field.set_error(None)
        if not ok:
            return

        payload = {
            "institution_name": self.boot_inst_name.text().strip() or "CAMPUS ONE University",
            "full_name": full_name,
            "institutional_id": inst_id,
            "email": email,
            "staff_number": self.boot_staff_no.text().strip() or "STAFF-001",
            "office_unit": self.boot_office.text().strip() or "Central Administration",
            "password": pw,
        }
        self.loading.setVisible(True)
        self.bootstrap_btn.setEnabled(False)

        def _ok(token_pair: dict[str, Any]) -> None:
            self.loading.setVisible(False)
            self.bootstrap_btn.setEnabled(True)
            self.toast_cb("Super Administrator provisioned.", "success")
            self.authenticated.emit(token_pair)

        def _err(exc: Exception) -> None:
            self.loading.setVisible(False)
            self.bootstrap_btn.setEnabled(True)
            msg = exc.message if isinstance(exc, ApiError) else str(exc)
            self.error_banner.show_error(msg, show_retry=False)

        self.runner.submit(lambda: self.api_client.bootstrap_super_admin(payload), _ok, _err)
