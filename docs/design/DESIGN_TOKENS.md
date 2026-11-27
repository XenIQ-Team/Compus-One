# DESIGN_TOKENS.md — CAMPUS ONE Design Token Reference

> **Source of Truth:** Extracted directly from `https://ui-sdk.dev/web.css` (`@layer ui-sdk :where(:root, :host)`) and `C:\Users\djali\.gemini\config\skills\ui-sdk\references\styles.md`. Exact OKLCH values were converted to sRGB Hex per the CSS Color 4 specification and verified for WCAG 2.1 contrast.

---

## 1. Color & Surface Tokens

### 1.1 Core `ui-sdk` Monochrome & Destructive Tokens

| CSS Token (`web.css`) | OKLCH Source (`light-dark(...)`) | Light Hex | Dark Hex | PySide6 Token Key | Jetpack Compose (`CampusOneColors`) |
| --- | --- | --- | --- | --- | --- |
| `--ui-background` | `oklch(1 0 0)` / `oklch(0.145 0 0)` | `#FFFFFF` | `#0A0A0A` | `background` | `background` |
| `--ui-foreground` | `oklch(0.145 0 0)` / `oklch(0.985 0 0)` | `#0A0A0A` | `#FAFAFA` | `foreground` | `foreground` |
| `--ui-muted` | `oklch(0.967 0 0)` / `oklch(0.226 0 0)` | `#F4F4F4` | `#1C1C1C` | `muted` | `muted` |
| `--ui-muted-foreground` | `oklch(0.528 0 0)` / `oklch(0.706 0 0)` | `#6B6B6B` | `#A0A0A0` | `muted_foreground` | `mutedForeground` |
| `--ui-border` | `oklch(0.919 0 0)` / `oklch(0.285 0 0)` | `#E4E4E4` | `#2A2A2A` | `border` | `border` |
| `--ui-input` | `oklch(0.64 0 0)` / `oklch(0.52 0 0)` | `#8C8C8C` | `#696969` | `input_border` | `inputBorder` |
| `--ui-primary` | `var(--ui-foreground)` | `#0A0A0A` | `#FAFAFA` | `primary` | `primary` |
| `--ui-primary-foreground` | `var(--ui-background)` | `#FFFFFF` | `#0A0A0A` | `primary_foreground` | `primaryForeground` |
| `--ui-destructive` | `oklch(0.552 0.224 25.5)` / `oklch(0.712 0.181 22.8)` | `#D60020` | `#FF6B6B` | `destructive` | `destructive` |
| `--ui-ring` | `oklch(0.913 0 0)` / `oklch(0.333 0 0)` | `#E2E2E2` | `#363636` | `ring` | `ring` |
| `--ui-ring-border` | `oklch(0.55 0 0)` / `oklch(0.62 0 0)` | `#717171` | `#868686` | `ring_border` | `ringBorder` |
| `--ui-overlay` | `oklch(1 0 0 / 0.7)` / `oklch(0 0 0 / 0.7)` | `#FFFFFFB3` | `#000000B3` | `overlay` | `overlay` (`alpha = 0.70f`) |

### 1.2 Derived Interaction Tints (From `web.css` `color-mix(in oklab, ...)`)

- **Primary Solid Hover:** `85% --ui-primary` + `15% --ui-background` → Light `#262626`, Dark `#DCDCDC`.
- **Destructive Subtle Fill / Border / Hover:**
  - Fill (`8%` destructive on background): Light `#FDF0F2`, Dark `#241414`
  - Border (`30%` destructive on background): Light `#F4B3BC`, Dark `#632828`
  - Hover (`14%` destructive on background): Light `#FAE2E5`, Dark `#331919`

### 1.3 CAMPUS ONE Institutional Status Extensions (OKLCH, WCAG AA Verified)

Used solely for workflow status pills (`Approved`, `Action Required`, `In Review`, `Server Online`) while keeping primary UI strictly `ui-sdk` monochrome:

| Token | OKLCH Source (Light / Dark) | Light Hex (Contrast vs `#FFFFFF`) | Dark Hex (Contrast vs `#0A0A0A`) |
| --- | --- | --- | --- |
| `--campus-success` | `oklch(0.50 0.155 148)` / `oklch(0.72 0.155 148)` | `#007928` (**5.58:1**) | `#55BE6A` (**8.45:1**) |
| `--campus-warning` | `oklch(0.55 0.145 70)` / `oklch(0.78 0.145 78)` | `#A55E00` (**5.00:1**) | `#EAAA36` (**9.71:1**) |
| `--campus-info` | `oklch(0.50 0.165 255)` / `oklch(0.71 0.145 250)` | `#0061BE` (**6.08:1**) | `#52A6F8` (**7.70:1**) |

### 1.4 Computed WCAG 2.1 Contrast Verification (`ui-sdk` Required Pairs)

| Foreground / Control Token | Background Token | Light Ratio | Dark Ratio | Requirement |
| --- | --- | --- | --- | --- |
| `--ui-foreground` | `--ui-background` | **19.80:1** | **18.97:1** | `>= 4.5:1` (Text AA) |
| `--ui-muted-foreground` | `--ui-background` | **5.33:1** | **7.57:1** | `>= 4.5:1` (Text AA) |
| `--ui-muted-foreground` | `--ui-muted` | **4.85:1** | **6.52:1** | `>= 4.5:1` (Text AA) |
| `--ui-destructive` | `--ui-background` | **5.41:1** | **7.13:1** | `>= 4.5:1` (Text AA) |
| `--ui-input` | `--ui-background` | **3.36:1** | **3.61:1** | `>= 3.0:1` (UI Control 1.4.11) |
| `--ui-ring-border` | `--ui-background` | **4.88:1** | **5.44:1** | `>= 3.0:1` (Focus Border 1.4.11) |

---

## 2. Spacing, Sizing & Radii Tokens

| Token | `web.css` Formula | Desktop (PySide6) | Android (Compose) | Usage |
| --- | --- | --- | --- | --- |
| `space.1` | `--ui-spacing * 1` | `4px` | `4.dp` | Tight icon/input gap, popup inner padding |
| `space.1_5` | `--ui-spacing * 1.5` | `6px` | `6.dp` | Button icon-to-label gap, checkbox-to-label gap |
| `space.2` | `--ui-spacing * 2` | `8px` | `8.dp` | Radio group item gap, form field spacing |
| `space.2_5` | `--ui-spacing * 2.5` | `10px` | `10.dp` | Input horizontal padding |
| `space.3` | `--ui-spacing * 3` | `12px` | `12.dp` | Button/tab horizontal padding |
| `space.4` | `--ui-spacing * 4` | `16px` | `16.dp` | Toast padding, panel padding, dialog stack gap |
| `space.6` | `--ui-spacing * 6` | `24px` | `24.dp` | Dialog/Drawer content padding, page section gap |
| `space.8` | `--ui-spacing * 8` | `32px` | `32.dp` (visual) / `48.dp` (touch) | Standard button, input, select-trigger, tab height |
| `space.20` | `--ui-spacing * 20` | `80px` | `80.dp` | Textarea minimum height |
| `radius.sm` | `calc(--ui-radius / 2)` | `3px` | `4.dp` | Checkbox, progress/meter track |
| `radius.md` | `--ui-radius` (themed) | `6px` | `6.dp` | Buttons, inputs, select triggers, segmented control, avatar |
| `radius.lg` | `calc(--ui-radius * 1.5)` | `9px` | `8.dp` | Dialogs, popovers, menus, select content, toasts |
| `radius.pill` | `calc(--ui-radius * 999)` | `9999px` | `CircleShape` | Switch track & thumb, slider thumb, radio button |

> **Note:** Raw `web.css` ships `--ui-radius: 0` as an unstyled baseline; CAMPUS ONE sets `--ui-radius = 6px` (`6dp`) globally so `styles.md` rule *"Above 0, switch and slider thumbs turn fully round"* applies uniformly.

---

## 3. Typography, Focus & Elevation Tokens

| Token | Desktop (PySide6) | Android (Jetpack Compose) |
| --- | --- | --- |
| `font.sans` | `"Segoe UI", "Inter", sans-serif` | `FontFamily.SansSerif` (`Roboto`) |
| `font.mono` | `"Cascadia Mono", "Consolas", monospace` | `FontFamily.Monospace` (`Roboto Mono`) |
| `text.xs` (`--ui-font-size - 0.0625rem`) | `12px` (`line-height: 18px`) | `12.sp` (`lineHeight = 16.sp`) |
| `text.control` (`--ui-font-size`) | `13px` (`line-height: 19.5px`) | `14.sp` (`lineHeight = 20.sp`) |
| `text.title` | `18px–20px` Semibold (`600`) | `18.sp–20.sp` SemiBold (`600`) |
| `focus.ring` | `1px` `--ui-ring-border` + `4px` outer `--ui-ring` | `1.5.dp` `ringBorder` + `3.dp` outer `ring` focus halo |
| `shadow.popup` | Light: `(0,1,2, 6%) + (0,8,24, 16%)`; Dark: `(0,1,2, 40%) + (0,8,24, 60%)` | Compose `shadowElevation = 6.dp` + `1.dp` `border` stroke |

---

## 4. Direct-Reuse Icon Geometry (`web.css` SVG Paths)

All 10 canonical `ui-sdk` icons use a `24×24` viewBox, `fill="none"`, `stroke="currentColor"`, `stroke-width="2"`, `stroke-linecap="square"` (except `star`, which is filled):

| Icon Name | Exact Path / Shape from `https://ui-sdk.dev/web.css` |
| --- | --- |
| `chevron` | `<path d='m6 9 6 6 6-6'/>` |
| `check` | `<path d='M20 6 9 17l-5-5'/>` |
| `minus` | `<path d='M5 12h14'/>` |
| `plus` | `<path d='M5 12h14M12 5v14'/>` |
| `x` | `<path d='M18 6 6 18M6 6l12 12'/>` |
| `eye` | `<path d='M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0'/><circle cx='12' cy='12' r='3'/>` |
| `eye-off` | `<path d='M10.733 5.076a10.744 10.744 0 0 1 11.205 6.575 1 1 0 0 1 0 .696 10.747 10.747 0 0 1-1.444 2.49'/><path d='M14.084 14.158a3 3 0 0 1-4.242-4.242'/><path d='M17.479 17.499a10.75 10.75 0 0 1-15.417-5.151 1 1 0 0 1 0-.696 10.75 10.75 0 0 1 4.446-5.143'/><path d='m2 2 20 20'/>` |
| `calendar` | `<path d='M8 2v4M16 2v4M3 10h18'/><rect x='3' y='4' width='18' height='18'/>` |
| `pipette` | `<path d='m2 22 1-1h3l9-9'/><path d='M3 21v-3l9-9'/><path d='m15 6 3.4-3.4a2.1 2.1 0 1 1 3 3L18 9l.4.4a2.1 2.1 0 1 1-3 3l-3.8-3.8a2.1 2.1 0 1 1 3-3l.4.4Z'/>` |
| `star` | `<path d='M12 1.5l3.1 7.2 7.9.7-6 5.2 1.8 7.7L12 18.2l-6.8 4.1 1.8-7.7-6-5.2 7.9-.7z'/>` (filled) |

---

## 5. Planned Single-Source Artifact (`shared/design-tokens.json` — Phase 1)

In Phase 1, all tokens in Sections 1–4 will be serialized into `shared/design-tokens.json` and consumed directly by:
- **Desktop:** `desktop/app/theme/tokens.py` (loads JSON at startup/packaging).
- **Android:** Gradle build task or verified Kotlin token constants checked against `shared/design-tokens.json` in unit tests so Desktop and Android never drift.
