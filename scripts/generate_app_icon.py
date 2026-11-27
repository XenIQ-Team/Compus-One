"""Generate the monochrome Vercel ui-sdk CAMPUS ONE application icon (.ico and .png)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

_REPO_ROOT = Path(__file__).resolve().parents[1]
_ASSETS_DIR = _REPO_ROOT / "desktop" / "assets"


def render_campus_icon(size: int = 256) -> Image.Image:
    """Render a crisp 256x256 monochrome campus pediment emblem on #0A0A0A."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Outer rounded square background (#0A0A0A) with #262626 border
    pad = int(size * 0.04)
    radius = int(size * 0.20)
    border_w = max(2, int(size * 0.025))
    draw.rounded_rectangle(
        [pad, pad, size - pad - 1, size - pad - 1],
        radius=radius,
        fill=(10, 10, 10, 255),
        outline=(38, 38, 38, 255),
        width=border_w,
    )

    white = (255, 255, 255, 255)
    # Crisp geometric campus pediment + three pillars
    cx = size // 2
    roof_top = int(size * 0.23)
    roof_base = int(size * 0.39)
    half_span = int(size * 0.28)
    draw.polygon(
        [(cx, roof_top), (cx - half_span, roof_base), (cx + half_span, roof_base)],
        fill=white,
    )

    # Architrave beam
    beam_top = int(size * 0.415)
    beam_bot = int(size * 0.455)
    draw.rectangle([cx - half_span, beam_top, cx + half_span, beam_bot], fill=white)

    # Three classical pillars
    pillar_top = int(size * 0.48)
    pillar_bot = int(size * 0.70)
    pillar_w = max(8, int(size * 0.075))
    for offset in (-int(size * 0.175), 0, int(size * 0.175)):
        px = cx + offset
        draw.rectangle(
            [px - pillar_w // 2, pillar_top, px + pillar_w // 2, pillar_bot],
            fill=white,
        )

    # Plinth base
    plinth_top = int(size * 0.725)
    plinth_bot = int(size * 0.775)
    plinth_span = int(size * 0.30)
    draw.rectangle(
        [cx - plinth_span, plinth_top, cx + plinth_span, plinth_bot], fill=white
    )
    return img


def main() -> int:
    _ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    master = render_campus_icon(256)
    png_path = _ASSETS_DIR / "campusone.png"
    ico_path = _ASSETS_DIR / "campusone.ico"
    master.save(png_path, format="PNG")
    master.save(
        ico_path,
        format="ICO",
        sizes=[
            (16, 16),
            (24, 24),
            (32, 32),
            (48, 48),
            (64, 64),
            (128, 128),
            (256, 256),
        ],
    )
    print(f"Generated {png_path} and {ico_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
