# DESIGN_SYSTEM.md — CAMPUS ONE Master Design System Specification

> **Design Authority:** Vercel `ui-sdk` (`C:\Users\djali\.gemini\config\skills\ui-sdk\`) + `https://ui-sdk.dev/web.css` + Vercel Design Engineering (`emil-design-eng`, `ask-sonner`, `break-ui`).  
> **Enforcement:** Both the Windows **PySide6** desktop application and the **Jetpack Compose** Android application MUST implement this exact design language using native controls. Never import React/HTML/CSS or substitute unstyled default Qt/Material themes.

---

## 1. Visual Identity & Core Principles

1. **Precision Institutional Monochrome:** Derived directly from `ui-sdk/web.css`. Surfaces use crisp neutral contrast (`#FFFFFF` / `#F4F4F4` in Light; `#0A0A0A` / `#1C1C1C` in Dark), hairline `1px` borders (`#E4E4E4` / `#2A2A2A`), and high-contrast ink (`#0A0A0A` / `#FAFAFA`).
2. **Restrained Semantic Accents:** Color is reserved strictly for destructive actions (`--ui-destructive`) and institutional workflow status indicators (`--campus-success`, `--campus-warning`, `--campus-info`). Never use decorative gradients, rainbow badges, or random accent fills.
3. **State Reads on Its Own (`>= 3:1`):** Per `ui-sdk/references/styles.md`, selected, pressed, focused, and invalid states MUST be unmistakable without relying on faint tints or a decorative stripe down one edge—use solid fills, clear border shifts (`--ui-ring-border`), outer `4px` focus rings (`--ui-ring`), or explicit weight changes.
4. **Cross-Platform Parity with Native Ergonomics:** Share identical tokens, radii, iconography, hierarchy, and state semantics across Windows and Android while respecting native input ergonomics (`32px` desktop pointer density vs. `48dp` mobile touch targets).

---

## 2. Theme Grammar & Surface Hierarchy

- **Light Mode (Default Institutional Daylight):** Pure white canvas (`#FFFFFF`), muted secondary surface (`#F4F4F4`), subtle borders (`#E4E4E4`), crisp control borders (`#8C8C8C`), obsidian primary fills (`#0A0A0A`) with white ink (`#FFFFFF`).
- **Dark Mode (System-Synced or User-Selected):** Obsidian canvas (`#0A0A0A`), elevated/muted surface (`#1C1C1C`), subtle borders (`#2A2A2A`), control borders (`#696969`), crisp white primary fills (`#FAFAFA`) with obsidian ink (`#0A0A0A`).
- **Elevation:** Flat bordered containment over heavy drop shadows. Only floating overlays (dialogs, popovers, dropdowns, toasts) carry `--ui-shadow` (`1px` subtle + `8px/24px` ambient) paired with a `1px` `--ui-border` outline.

---

## 3. Typography, Spacing & Density Rules

- **Base Grid:** `--ui-spacing = 4px` (Desktop) / `4dp` (Android). Every padding, gap, height, and margin is a multiple of `4` (`0.5x`, `1x`, `1.5x`, `2x`, `2.5x`, `3x`, `4x`, `6x`, `8x`).
- **Typography Scale:**
  - **Desktop (`Segoe UI`, fallback system sans; `Cascadia Mono` / `Consolas` for IDs, hashes, logs):** Base control/body `13px` (`0.8125rem`), line-height `1.5`; field labels/descriptions/errors `12px` (`font-weight: 500` on labels); page titles `20px` semibold; section headings `16px` semibold.
  - **Android (`Roboto` / system sans; `Roboto Mono` for IDs/codes):** Body `14sp` (readable mobile baseline), control labels `14sp` medium, field labels/helpers `12sp` medium, screen titles `20sp` semibold.
  - **Tabular Numerals:** All counts, request IDs, dates, timestamps, port numbers, and table metrics MUST use tabular figures (`font-variant-numeric: tabular-nums` / `fontFeatureSettings = "tnum"` in Compose / monospace or tabular font variants in Qt) so live updates never jitter.
- **Radius Policy:** Raw `web.css` defaults `--ui-radius: 0`; CAMPUS ONE applies the documented `ui-sdk` themed override (`6px` Desktop / `6dp` Android) for inputs, buttons, and cards; `1.5x` (`9px`/`8dp`) for popups, dialogs, and toasts; `0.5x` (`3px`/`4dp`) for checkboxes and progress tracks; and full pill (`9999px`) for switch tracks/thumbs and slider thumbs (`styles.md` line 24).
- **Density & Hit Targets:**
  - Desktop controls: `32px` height (`8 * spacing`), textarea min-height `80px` (`20 * spacing`).
  - Android touch controls: `48dp` minimum interactive touch target (matching `web.css` line 3447 `2.75rem` / `44px` minimum pointer/touch expansion) even when the visible border or icon box is compact (e.g., `16dp` checkbox inside a `48dp` touch wrapper).

---

## 4. Motion & Interaction Framework (Emil Kowalski / `emil-design-eng` + `ask-sonner`)

1. **Should It Animate?**
   - **Never animate** high-frequency keyboard actions (table row navigation, tab switching via keyboard, command-palette open/close, focus ring movement).
   - **Animate subtly (`<= 250ms`)** for occasional spatial transitions (dialogs, drawers, popovers, toasts, switch thumb slide).
2. **Curves & Timing:**
   - Primary enter/exit easing: strong `ease-out` (`cubic-bezier(0.23, 1, 0.32, 1)`). Never `ease-in`.
   - Button/press feedback: `100–160ms`, subtle `scale(0.97)` on press.
   - Popovers/menus/selects: `150–200ms`, scale from `0.95` + `opacity: 0` anchored at trigger origin (never `scale(0)`).
   - Dialogs/modals: `200–250ms`, centered `scale(0.95) -> 1.0` + `opacity: 0 -> 1`.
   - Drawers/bottom sheets: `250ms` (`cubic-bezier(0.32, 0.72, 0, 1)`), interruptible drag/velocity dismiss.
3. **Toasts (`ask-sonner` rules):**
   - Single root toast host per application window/scaffold (never duplicate per screen).
   - Support loading → success/error in-place updates by toast ID; non-blocking stacking; pause auto-dismiss when hovered/focused or window inactive.
4. **Reduced Motion:** Respect OS reduced-motion preferences by replacing positional/scale motion with brief (`<= 150ms`) opacity fades or instant transitions.

---

## 5. Data Resilience, States & Accessibility (`break-ui` + WCAG 2.1 AA)

- **Truncation & Wrapping Rules:**
  - **Wrap** primary identifiers a person must read completely (student/teacher full names, request titles in detail views).
  - **End-truncate with full tooltip/detail view** for secondary summaries/descriptions.
  - **Middle-truncate** filenames (`Q3-transcript…v2-signed.pdf`), long institutional emails, and SHA/QR hashes so suffixes remain distinguishable.
  - **Never truncate** numbers, counts, dates, statuses, or action buttons.
- **Required Screen States:** Every data-driven screen MUST explicitly render **Loading** (skeleton/spinner with status semantics), **Empty** (clear explanation + primary recovery action), **Error** (actionable retry + diagnostic code, never silent failure), and **Populated** states.
- **WCAG 2.1 AA:** All text pairs verified `>= 4.5:1`; all control borders, focus rings, and active state indicators verified `>= 3.0:1` (exact contrast numbers in [docs/design/DESIGN_TOKENS.md](docs/design/DESIGN_TOKENS.md)).

---

## 6. Reference Specifications

- [docs/design/DESIGN_TOKENS.md](docs/design/DESIGN_TOKENS.md) — Exact OKLCH-to-Hex color tables, WCAG contrast proofs, spacing, radii, typography, shadows, and SVG icon paths.
- [docs/design/COMPONENT_MAPPING.md](docs/design/COMPONENT_MAPPING.md) — 1:1 component specification mapping `ui-sdk` slots to PySide6 and Jetpack Compose.
- [docs/design/VERCEL_RESOURCES_AUDIT.md](docs/design/VERCEL_RESOURCES_AUDIT.md) — Inspected Vercel library inventory, classification, and exclusion rules.
