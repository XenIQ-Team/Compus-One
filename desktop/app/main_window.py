"""Main native PySide6 window with authentication gate, role-scoped navigation, topbar, search, and account menu."""

from __future__ import annotations

from typing import Any, Literal

from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.api_client.client import ApiError, BackendApiClient
from app.api_client.worker import AsyncTaskRunner
from app.components import (
    CampusBadge,
    CampusButton,
    CampusSearchDialog,
    CampusSidebar,
    CampusToastHost,
)
from app.config import DesktopConfig
from app.resources import app_icon_path
from app.server_host.manager import ServerHostManager
from app.state import SessionState
from app.theme.stylesheet import apply_theme
from app.theme.tokens import load_theme_tokens
from app.views.academics_view import AcademicsView
from app.views.account_dialogs import ChangePasswordDialog, ProfileDialog
from app.views.admins_roles_view import AdminsRolesView
from app.views.ai_assistant_view import AiAssistantView
from app.views.audit_logs_view import AuditLogsView
from app.views.dashboard_view import DashboardView
from app.views.login_view import LoginView
from app.views.notifications_view import NotificationsView
from app.views.reports_view import ReportsView
from app.views.requests_view import RequestsView
from app.views.server_control_view import ServerControlView
from app.views.settings_view import SettingsView
from app.views.students_view import StudentsView
from app.views.teachers_view import TeachersView
from app.views.users_view import UsersView


class CampusMainWindow(QMainWindow):
    """Primary native PySide6 desktop shell aligned with Vercel ui-sdk."""

    _session_expired_signal = Signal()

    def __init__(self, config: DesktopConfig | None = None) -> None:
        super().__init__()
        self.config = config or DesktopConfig.load()
        self.tokens = load_theme_tokens(self.config.theme_mode)
        self.session = SessionState()
        self.api_client = BackendApiClient(
            self.config.backend_url,
            self.config.device_id,
            ca_cert_path=self.config.ca_cert_path or None,
        )
        self.api_client.on_tokens_refreshed = lambda tp: self.session.set_token_pair(tp)
        self._session_expired_signal.connect(self._on_session_expired)
        self.api_client.on_session_expired = self._session_expired_signal.emit
        self.runner = AsyncTaskRunner(self)
        self.server_manager = ServerHostManager()

        self.setWindowTitle("CAMPUS ONE — Institutional Console")
        icon_file = app_icon_path()
        if icon_file is not None:
            self.setWindowIcon(QIcon(str(icon_file)))
        self.resize(1240, 780)
        self.setMinimumSize(960, 620)

        central = QWidget()
        self.setCentralWidget(central)
        shell_layout = QHBoxLayout(central)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)

        self.sidebar = CampusSidebar(width_px=self.tokens.sidebar_width_px)
        shell_layout.addWidget(self.sidebar)

        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        # Header / Topbar
        topbar = QFrame()
        topbar.setProperty("data-slot", "topbar")
        topbar.setFixedHeight(50)
        top_layout = QHBoxLayout(topbar)
        top_layout.setContentsMargins(20, 0, 20, 0)
        top_layout.setSpacing(8)

        self.route_header = QLabel("Sign In")
        self.route_header.setProperty("role", "heading")
        top_layout.addWidget(self.route_header, 1)

        self.lan_status_badge = CampusBadge("LAN: Ready", tone="neutral")
        self.search_btn = CampusButton("Search  (Ctrl+K)", variant="default")
        self.search_btn.clicked.connect(self.open_search_dialog)
        self.notif_btn = CampusButton("Alerts (0)", variant="default")
        self.notif_btn.clicked.connect(lambda: self.navigate_to("notifications"))
        self.theme_btn = CampusButton("Theme", variant="default")
        self.theme_btn.clicked.connect(self._toggle_theme_quick)
        self.role_badge = CampusBadge("Not Signed In", tone="neutral")
        self.account_btn = CampusButton("Account", variant="solid")
        self.account_btn.clicked.connect(self._show_account_menu)

        for w in (
            self.lan_status_badge,
            self.search_btn,
            self.notif_btn,
            self.theme_btn,
            self.role_badge,
            self.account_btn,
        ):
            top_layout.addWidget(w)

        right_col.addWidget(topbar)

        self.stack = QStackedWidget()
        right_col.addWidget(self.stack, 1)
        shell_layout.addLayout(right_col, 1)

        self.toast_host = CampusToastHost(self)

        # Instantiate all real views
        self.login_view = LoginView(self.config, self.api_client, self.runner, self.toast_host.show_toast)
        self.dashboard_view = DashboardView(self.session, self.api_client, self.runner)
        self.students_view = StudentsView(self.session, self.api_client, self.runner, self.toast_host.show_toast)
        self.teachers_view = TeachersView(self.session, self.api_client, self.runner, self.toast_host.show_toast)
        self.users_view = UsersView(self.session, self.api_client, self.runner, self.toast_host.show_toast)
        self.admins_roles_view = AdminsRolesView(self.session, self.api_client, self.runner, self.toast_host.show_toast)
        self.academics_view = AcademicsView(self.session, self.api_client, self.runner, self.toast_host.show_toast)
        self.requests_view = RequestsView(self.session, self.api_client, self.runner, self.toast_host.show_toast)
        self.ai_assistant_view = AiAssistantView(self.session, self.api_client, self.runner, self.toast_host.show_toast)
        self.notifications_view = NotificationsView(self.session, self.api_client, self.runner, self.toast_host.show_toast)
        self.reports_view = ReportsView(self.session, self.api_client, self.runner, self.toast_host.show_toast)
        self.audit_logs_view = AuditLogsView(self.session, self.api_client, self.runner, self.toast_host.show_toast)
        self.server_view = ServerControlView(
            self.config,
            self.server_manager,
            self.api_client,
            self.session,
            self.runner,
            self.toast_host.show_toast,
        )
        self.settings_view = SettingsView(
            self.config,
            self.api_client,
            self.session,
            self.runner,
            self.toast_host.show_toast,
        )

        self._routes: dict[str, tuple[QWidget, str]] = {
            "login": (self.login_view, "Sign In & Initial Setup"),
            "dashboard": (self.dashboard_view, "Dashboard"),
            "students": (self.students_view, "Students"),
            "teachers": (self.teachers_view, "Teachers"),
            "users": (self.users_view, "Users"),
            "admins_roles": (self.admins_roles_view, "Admins & Roles"),
            "academics": (self.academics_view, "Academic Records"),
            "requests": (self.requests_view, "Document Requests"),
            "ai_assistant": (self.ai_assistant_view, "Local AI Assistant"),
            "notifications": (self.notifications_view, "Notifications & Announcements"),
            "reports": (self.reports_view, "Operational Reports"),
            "audit": (self.audit_logs_view, "Audit Logs"),
            "server": (self.server_view, "Server Control Center"),
            "settings": (self.settings_view, "Settings & Configuration"),
        }
        for widget, _ in self._routes.values():
            self.stack.addWidget(widget)

        # Signals
        self.sidebar.route_selected.connect(self.navigate_to)
        self.login_view.authenticated.connect(self.apply_authenticated_session)
        self.login_view.open_server_requested.connect(lambda: self.navigate_to("server"))
        self.login_view.open_settings_requested.connect(lambda: self.navigate_to("settings"))
        self.dashboard_view.navigate_requested.connect(self.navigate_to)
        self.notifications_view.unread_count_changed.connect(self._update_unread_badge)
        self.server_view.server_state_changed.connect(self._on_server_changed)
        self.settings_view.theme_toggled.connect(self.set_theme_mode)
        self.settings_view.server_url_changed.connect(self._on_server_url_changed)
        self.settings_view.config_updated.connect(lambda _: self._on_config_updated())

        # Global Ctrl+K shortcut
        self._search_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self._search_shortcut.activated.connect(self.open_search_dialog)

        # Background heartbeat + sync cursor polling timer when authenticated
        self._heartbeat_timer = QTimer(self)
        self._heartbeat_timer.setInterval(20_000)
        self._heartbeat_timer.timeout.connect(self._send_heartbeat)

        self.apply_current_theme()
        self._rebuild_navigation()
        self.navigate_to("login")

    def _rebuild_navigation(self) -> None:
        self.sidebar.clear_items()
        authed = self.session.is_authenticated
        self.search_btn.setVisible(authed)
        self.notif_btn.setVisible(authed)
        self.account_btn.setVisible(authed)

        if not authed:
            self.role_badge.set_tone("Not Signed In", "neutral")
            self.sidebar.add_section_label("ACCESS")
            self.sidebar.add_item("login", "Sign In / Setup")
            self.sidebar.add_item("server", "Server Control Center")
            self.sidebar.add_item("settings", "Settings")
            self.sidebar.finish()
            return

        role = self.session.role or ""
        role_labels = {
            "super_admin": ("Super Admin", "info"),
            "admin": ("Administrator", "neutral"),
            "teacher": ("Teacher", "neutral"),
        }
        lbl, tone = role_labels.get(role, (role, "neutral"))
        self.role_badge.set_tone(lbl, tone)  # type: ignore[arg-type]
        self.account_btn.setText(self.session.full_name or "Account")

        self.sidebar.add_section_label("OVERVIEW")
        self.sidebar.add_item("dashboard", "Dashboard")

        if role in {"super_admin", "admin"}:
            self.sidebar.add_section_label("PEOPLE & ROLES")
            self.sidebar.add_item("students", "Students")
            self.sidebar.add_item("teachers", "Teachers")
            self.sidebar.add_item("users", "Users")
            if role == "super_admin":
                self.sidebar.add_item("admins_roles", "Admins & Roles")

            self.sidebar.add_section_label("OPERATIONS")
            self.sidebar.add_item("academics", "Academic Records")
            self.sidebar.add_item("requests", "Document Requests")
            self.sidebar.add_item("ai_assistant", "Local AI Assistant")
            self.sidebar.add_item("notifications", "Notifications")
            self.sidebar.add_item("reports", "Reports & Exports")
            self.sidebar.add_item("audit", "Audit Logs")

            self.sidebar.add_section_label("PLATFORM")
            self.sidebar.add_item("server", "Server Control Center")
            self.sidebar.add_item("settings", "Settings")
        else:
            # Teacher role
            self.sidebar.add_section_label("TEACHING WORKSPACE")
            self.sidebar.add_item("students", "My Students")
            self.sidebar.add_item("academics", "My Courses")
            self.sidebar.add_item("requests", "Course Requests")
            self.sidebar.add_item("ai_assistant", "Local AI Search")
            self.sidebar.add_item("notifications", "Notifications")
            self.sidebar.add_item("teachers", "My Faculty Profile")

            self.sidebar.add_section_label("PREFERENCES")
            self.sidebar.add_item("settings", "Settings")

        self.sidebar.finish()

    def apply_authenticated_session(self, token_pair: dict[str, Any]) -> None:
        """Install authenticated session, tokens, and transition to role-specific workspace."""
        self.session.set_token_pair(token_pair)
        self.api_client.set_tokens(token_pair.get("access_token"), token_pair.get("refresh_token"))
        self._rebuild_navigation()
        self._heartbeat_timer.start()
        self._send_heartbeat()
        self.navigate_to("dashboard")
        self.toast_host.show_toast(f"Welcome, {self.session.full_name}.", "success")

    def sign_out(self) -> None:
        self._heartbeat_timer.stop()
        at = self.api_client.access_token
        rt = self.api_client.refresh_token
        was_authed = self.session.is_authenticated and bool(at)
        self.session.clear()
        self.api_client.clear_tokens()
        if was_authed:
            self.runner.submit(
                lambda: self.api_client.logout_with_tokens(at, rt),
                lambda _: None,
                lambda _: None,
            )
        self._rebuild_navigation()
        self.navigate_to("login")
        self.toast_host.show_toast("Signed out.", "info")

    def _on_server_url_changed(self, _new_url: str) -> None:
        if self.session.is_authenticated:
            self.sign_out()
            self.toast_host.show_toast("Server URL changed — signed out for security.", "warning")

    def navigate_to(self, route_key: str) -> None:
        if route_key not in self._routes:
            return
        if self.session.is_authenticated and route_key not in self.sidebar._buttons and route_key != "login":
            self.toast_host.show_toast("You are not authorized to open this module.", "warning")
            return
        widget, label = self._routes[route_key]
        self.stack.setCurrentWidget(widget)
        self.route_header.setText(label)
        self.sidebar.set_active(route_key)

        refresh_fn = getattr(widget, "refresh", None)
        if callable(refresh_fn):
            refresh_fn()
        elif route_key == "login":
            self.login_view.probe_backend()
        elif route_key == "server":
            self.server_view.refresh_status()

    def open_search_dialog(self) -> None:
        if not self.session.is_authenticated:
            return
        dlg = CampusSearchDialog(self.api_client, self.runner, parent=self)
        dlg.navigate_requested.connect(self.navigate_to)
        dlg.exec()

    def _show_account_menu(self) -> None:
        if not self.session.is_authenticated:
            return
        menu = QMenu(self)
        act_profile = menu.addAction("My Profile")
        act_pw = menu.addAction("Change Password")
        menu.addSeparator()
        act_out = menu.addAction("Sign Out")

        chosen = menu.exec(self.account_btn.mapToGlobal(self.account_btn.rect().bottomLeft()))
        if chosen == act_profile:
            dlg = ProfileDialog(
                self.session,
                self.api_client,
                self.runner,
                lambda u: self.session.set_user(u),
                self.toast_host.show_toast,
                parent=self,
            )
            dlg.exec()
        elif chosen == act_pw:
            if ChangePasswordDialog(self.api_client, self.runner, self.toast_host.show_toast, parent=self).exec():
                self.sign_out()
                self.toast_host.show_toast("Password updated. Please sign in with your new password.", "info")
        elif chosen == act_out:
            self.sign_out()

    def _update_unread_badge(self, count: int, unread_messages: int | None = None) -> None:
        prev = self.session.unread_notifications
        self.session.unread_notifications = count
        if unread_messages and unread_messages > 0:
            self.notif_btn.setText(f"Alerts ({count}) · Msg ({unread_messages})")
        else:
            self.notif_btn.setText(f"Alerts ({count})")
        if count > prev and prev >= 0 and self.session.is_authenticated:
            delta = count - prev
            self.toast_host.show_toast(f"{delta} new institutional notification(s).", "info")

    def _on_session_expired(self) -> None:
        if not self.session.is_authenticated:
            return
        self._heartbeat_timer.stop()
        self.session.clear()
        self.api_client.clear_tokens()
        self.lan_status_badge.set_tone("Session Expired", "warning")
        self._rebuild_navigation()
        self.navigate_to("login")
        self.login_view.error_banner.show_error(
            "Your session expired or was revoked. Please sign in again.",
            show_retry=False,
        )
        self.toast_host.show_toast("Session expired — please sign in again.", "warning")

    def _send_heartbeat(self) -> None:
        if not self.session.is_authenticated:
            return

        def _do():
            self.api_client.heartbeat()
            return self.api_client.get_sync_status()

        def _ok(res: dict[str, Any]) -> None:
            self.lan_status_badge.set_tone("LAN: Online", "success")
            self._update_unread_badge(
                int(res.get("unread_notifications", 0)),
                int(res.get("unread_messages", 0)),
            )

        def _err(exc: Exception) -> None:
            if isinstance(exc, ApiError) and exc.code == "CONNECTION_FAILED":
                self.lan_status_badge.set_tone("LAN: Offline", "destructive")

        self.runner.submit(_do, _ok, _err)

    def _on_server_changed(self) -> None:
        self.api_client.base_url = self.config.backend_url
        self.api_client.ca_cert_path = self.config.ca_cert_path
        self.settings_view.url_input.setText(self.config.backend_url)
        self.settings_view.ca_input.setText(self.config.ca_cert_path)
        if not self.session.is_authenticated:
            self.login_view.probe_backend()

    def _on_config_updated(self) -> None:
        if not self.session.is_authenticated:
            self.login_view.probe_backend()

    def _toggle_theme_quick(self) -> None:
        next_mode: Literal["light", "dark"] = "dark" if self.tokens.mode == "light" else "light"
        self.config.theme_mode = next_mode
        self.config.save()
        self.settings_view.dark_switch.setChecked(next_mode == "dark")
        self.set_theme_mode(next_mode)

    def set_theme_mode(self, mode: Literal["light", "dark"]) -> None:
        self.tokens = load_theme_tokens(mode)
        self.apply_current_theme()

    def apply_current_theme(self) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, self.tokens)
        c = self.tokens.colors
        self.login_view.apply_theme_colors(c.muted_foreground)
        self.settings_view.dark_switch.apply_colors(
            bg_off=c.muted,
            border_off=c.input_border,
            thumb_off=c.foreground,
            bg_on=c.primary,
            thumb_on=c.primary_foreground,
        )
        self.theme_btn.setText("Light Mode" if self.tokens.mode == "dark" else "Dark Mode")

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self.toast_host.reposition()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._heartbeat_timer.stop()
        self.runner.shutdown(wait_ms=2000)
        super().closeEvent(event)
