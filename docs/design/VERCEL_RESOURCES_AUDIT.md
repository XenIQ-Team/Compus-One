# VERCEL_RESOURCES_AUDIT.md — Inspected Vercel UI/UX Library Audit & Usage Record

> **Purpose:** Satisfies the mandatory Phase 0 requirement to discover, inspect, classify, and document the installed Vercel UI/UX library before any interface implementation begins.

---

## 1. Discovered & Inspected Vercel Resources

During the Phase 0 environment audit, the following installed Vercel UI/UX skills and authoritative specifications were located and read directly:

| Resource | Exact Location / Source | Inspected Contents |
| --- | --- | --- |
| **Vercel `ui-sdk` Skill** | `C:\Users\djali\.gemini\config\skills\ui-sdk\SKILL.md` (mirrored at `C:\Users\djali\.agents\skills\ui-sdk\`) | Architecture of behavior primitives, slot naming (`data-slot`), state attributes (`data-open`, `data-pressed`, `data-checked`, `data-disabled`), accessibility rules, contrast minimums (`4.5:1` / `3:1`). |
| **`ui-sdk` Component & Interface Guide** | `C:\Users\djali\.gemini\config\skills\ui-sdk\references\build-interface.md` | Full 45-row component selection matrix (Button, Switch, Toggle, Checkbox, Radio, Segmented Control, Select, Listbox, Combobox, Command, Input, NumberInput, PasswordInput, OTP, Date/Calendar, FileInput, Field, Dialog, AlertDialog, Drawer, Popover, Menu, Menubar, Toolbar, Tooltip, Tabs, Accordion, Tree, Pagination, Resizable, ScrollArea, Toast, Progress, Meter, Avatar, Separator). |
| **`ui-sdk` Styling & Token Guide** | `C:\Users\djali\.gemini\config\skills\ui-sdk\references\styles.md` | Complete `--ui-*` CSS token taxonomy, `light-dark()` theme grammar, 10 built-in icon masks, control heights (`8 * spacing`), textarea height (`20 * spacing`), radius-to-pill thumb rule, WCAG contrast pairs. |
| **`ui-sdk` Interaction Patterns** | `C:\Users\djali\.gemini\config\skills\ui-sdk\references\patterns.md` | Roving focus, grid arrow movement, multi-select rules, typeahead, focus recovery, and Stepper specification (`aria-current="step"`). |
| **`ui-sdk` Testing, Agent & Primitive Specs** | `references/create-component.md`, `references/testing.md`, `references/agent-ready.md`, `references/web-components.md` | Focus traps, `Escape` ownership, `aria-disabled` vs `disabled`, confirmation gating for destructive actions. |
| **Authoritative `ui-sdk` Stylesheet & Web Doc** | `https://ui-sdk.dev/web.css` (87,096 bytes) & `https://ui-sdk.dev/web.md` (referenced in `styles.md` line 10) | Exact OKLCH color definitions, 247 `data-slot` rules across 52 component families, exact spacing/padding/border/shadow/radius formulas, touch-target expansion (`2.75rem`), and 10 exact SVG icon paths. |
| **Vercel Design Engineering (`emil-design-eng`)** | `C:\Users\djali\.gemini\config\skills\emil-design-eng\SKILL.md` | Animation decision framework (never animate keyboard-repeated actions, `<= 250ms`, strong `ease-out` `cubic-bezier(0.23, 1, 0.32, 1)`, `scale(0.95)` entry, `scale(0.97)` press feedback, reduced-motion). |
| **Sonner Toast Spec (`ask-sonner`)** | `C:\Users\djali\.gemini\config\skills\ask-sonner\SKILL.md` | Single root toaster per app, loading → success/error updates by toast ID, non-blocking stacking, theme sync. |
| **Adversarial UI Resilience (`break-ui`)** | `C:\Users\djali\.gemini\config\skills\break-ui\SKILL.md` | Worst-case real-world data rules (long names, unbreakable emails, tabular numbers, pluralization, end vs middle truncation, empty/1-item/1000-row testing). |

---

## 2. Runtime Package Check

- Inspected `npm list -g` (`C:\Users\djali\AppData\Roaming\npm\node_modules`), pnpm store (`C:\Users\djali\AppData\Local\pnpm`), and workspace (`c:\Projects\CAMPUS ONE`).
- **Finding:** No `@ui-sdk/*` npm packages are installed on disk, and **none may be installed or imported** because CAMPUS ONE is strictly native **PySide6** + **Jetpack Compose** (both Prompt 0 §2–3 and the Global UI SDK Rule prohibit introducing `@ui-sdk/*` into non-web / native Android / Python projects).

---

## 3. Classification of Vercel Resources for CAMPUS ONE

| Classification | Specific Resources | How CAMPUS ONE Uses Them |
| --- | --- | --- |
| **Direct Reuse (Design Authority, Tokens & Vector Geometry)** | • Exact OKLCH → sRGB Light/Dark color tokens (`--ui-*`)<br>• Spacing unit (`4px`/`4dp`), control heights (`32px`), dialog padding (`24px`) & max-width (`448px`)<br>• WCAG contrast pair contracts (`>= 4.5:1` text, `>= 3:1` controls)<br>• All 10 SVG icon paths (`chevron`, `check`, `minus`, `plus`, `x`, `eye`, `eye-off`, `calendar`, `pipette`, `star`)<br>• Motion curves & duration thresholds (`emil-design-eng`)<br>• Toast & worst-case data rules (`ask-sonner`, `break-ui`) | Serialized into [DESIGN_TOKENS.md](DESIGN_TOKENS.md) (and `shared/design-tokens.json` in Phase 1) and loaded directly by PySide6 QSS/QPainter and Jetpack Compose `CampusOneTheme`. |
| **Native Adaptation Required (Components & Behaviors)** | • All `ui-sdk` composite controls (`Button`, `Field`, `Input`, `PasswordInput`, `NumberInput`, `OTPInput`, `Checkbox`, `Radio`, `Switch`, `Select`, `Combobox`, `Command`, `Dialog`, `AlertDialog`, `Drawer`, `Popover`, `Menu`, `Tabs`, `Accordion`, `Tree`, `Stepper`, `Progress`, `Avatar`, `Toast`)<br>• Keyboard roving focus, `Escape` dismissal, `aria-disabled` focus retention, `2.75rem`/`48dp` mobile touch target expansion | Translated 1:1 into native **PySide6** `QWidget` classes and native **Jetpack Compose** composables per [COMPONENT_MAPPING.md](COMPONENT_MAPPING.md). |
| **Strictly Excluded (Web/JS Runtime)** | • `@ui-sdk/react`, `@ui-sdk/vue`, `@ui-sdk/svelte`, `@ui-sdk/solid`, `@ui-sdk/web`, `@ui-sdk/core` JS runtime<br>• `web.css` loaded via browser/WebView<br>• React JSX, HTML DOM `data-slot`, WebMCP `document.modelContext`, Vitest/jsdom harnesses | **Never installed, imported, or bundled.** Native `pytest-qt` and JUnit/Compose UI tests replace jsdom tests. |

---

## 4. Enforcement Rule for Future Development Phases

1. Every new Desktop widget or Android composable created in Phases 4–7 MUST reference its corresponding `ui-sdk` row in [COMPONENT_MAPPING.md](COMPONENT_MAPPING.md).
2. Every visual color, spacing, radius, and font size MUST come from [DESIGN_TOKENS.md](DESIGN_TOKENS.md) / `shared/design-tokens.json`—hardcoded arbitrary hex colors or unstyled default widgets are rejected in code review.
3. Every screen MUST pass the `break-ui` worst-case data checklist in Phase 8 before release packaging.
