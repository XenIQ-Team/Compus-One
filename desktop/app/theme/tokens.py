"""Loads shared/design-tokens.json into typed PySide6 theme tokens."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from app.resources import shared_dir


def _tokens_path() -> Path:
    return shared_dir() / "design-tokens.json"


@dataclass(frozen=True)
class ColorTokens:
    background: str
    foreground: str
    muted: str
    muted_foreground: str
    border: str
    input_border: str
    primary: str
    primary_foreground: str
    primary_hover: str
    destructive: str
    destructive_subtle_bg: str
    destructive_subtle_border: str
    destructive_subtle_hover: str
    ring: str
    ring_border: str
    overlay: str
    success: str
    warning: str
    info: str


@dataclass(frozen=True)
class ThemeTokens:
    mode: Literal["light", "dark"]
    colors: ColorTokens
    font_sans: str
    font_mono: str
    xs_px: int
    control_px: int
    heading_px: int
    title_px: int
    radius_sm: int
    radius_md: int
    radius_lg: int
    control_height_px: int
    sidebar_width_px: int


def load_theme_tokens(mode: Literal["light", "dark"] = "light") -> ThemeTokens:
    """Read canonical ui-sdk tokens from shared/design-tokens.json."""
    raw = json.loads(_tokens_path().read_text(encoding="utf-8"))
    colors_dict = raw["colors"][mode]
    typo = raw["typography"]["desktop"]
    radii = raw["radii"]
    controls = raw["controls"]
    return ThemeTokens(
        mode=mode,
        colors=ColorTokens(**colors_dict),
        font_sans=typo["font_sans"],
        font_mono=typo["font_mono"],
        xs_px=int(typo["xs_px"]),
        control_px=int(typo["control_px"]),
        heading_px=int(typo["heading_px"]),
        title_px=int(typo["title_px"]),
        radius_sm=int(radii["sm"]),
        radius_md=int(radii["md"]),
        radius_lg=int(radii["lg"]),
        control_height_px=int(controls["desktop_height_px"]),
        sidebar_width_px=int(controls["sidebar_width_px"]),
    )
