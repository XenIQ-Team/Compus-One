"""Reusable native PySide6 components mapped to Vercel ui-sdk."""

from app.components.buttons import CampusButton
from app.components.dialogs import CampusConfirmDialog, CampusDialog
from app.components.inputs import (
    CampusCheckbox,
    CampusField,
    CampusInput,
    CampusSelect,
    CampusSwitch,
    CampusTextarea,
)
from app.components.navigation import CampusSidebar
from app.components.search_dialog import CampusSearchDialog
from app.components.states import CampusEmptyState, CampusErrorBanner, CampusLoadingState
from app.components.surfaces import CampusBadge, CampusCard, CampusSeparator
from app.components.tables import CampusPaginationBar, CampusTable
from app.components.toast import CampusToastHost

__all__ = [
    "CampusBadge",
    "CampusButton",
    "CampusCard",
    "CampusCheckbox",
    "CampusConfirmDialog",
    "CampusDialog",
    "CampusEmptyState",
    "CampusErrorBanner",
    "CampusField",
    "CampusInput",
    "CampusLoadingState",
    "CampusPaginationBar",
    "CampusSearchDialog",
    "CampusSelect",
    "CampusSeparator",
    "CampusSidebar",
    "CampusSwitch",
    "CampusTable",
    "CampusTextarea",
    "CampusToastHost",
]
