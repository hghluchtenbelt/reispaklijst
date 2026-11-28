# DESIGN.md — Reispaklijst.nl

Locked design system for all pages of `reispaklijst.nl`, audited against **Hallmark v2.0** and **avoid-ai-design v0.5**.

## Art Direction
**Dutch Cartographic & Wayfinding Utility** (inspired by Bosatlas maps, Schiphol Mijksenaar signage, and Dutch railway timetables). Practical, calm, high-contrast, zero ornamental chrome. The map and checklist are the product; everything else steps back.

## Color Tokens (`:root`)
- `--paper: #f6f7f5` — Cool archival paper page canvas
- `--surface: #ffffff` — Primary sheet / card surface
- `--surface-2: #ecefe9` — Subtle recessed table / control surface
- `--ink: #11161b` — Primary ink (headings, body, active controls)
- `--ink-2: #434e59` — Secondary prose and labels (WCAG AA+)
- `--ink-3: #63707d` — Subtle hints and counts
- `--line: #d6dde3` / `--line-strong: #9aa9b8` — Crisp structural hairlines
- `--cobalt: #1446a0` / `--cobalt-2: #0d337a` / `--cobalt-soft: #eaf0fa` — Primary interactive accent, selected countries on the map, primary actions
- `--forest: #14634b` / `--forest-bg: #e6f3ee` / `--forest-line: #a7d5c6` — EU-roaming valid, packed progress, positive checks
- `--signal: #7a5400` / `--signal-bg: #fdf5d7` / `--signal-line: #e9cf7c` — Schiphol wayfinding amber for adapter/visa/border notices
- `--sea: #d6e6f2` / `--land: #ffffff` / `--coast: #7b9db9` / `--land-hover: #bed8ee` — Cartographic map palette

## Typography
- **Single Face:** `IBM Plex Sans` throughout, with `font-variant-numeric: tabular-nums` for ISO country codes (`JP`, `TH`), durations (`14d`), voltages (`230V`), and prices (`€ 4,49`). Sentence case, tight display tracking `-0.025em`, single weight and single color per heading — never italic word accents, never tracked ALL-CAPS eyebrows, never decorative monospace labels.

## Structural Invariants
- Zero literal colors or `font-family` declarations outside `:root`.
- `overflow-x: clip` on `html` and `body`.
- Instant `:focus-visible` ring (`2px solid var(--cobalt)`) on every interactive control.
- Zero `transition: all`, zero `backdrop-filter` glassmorphism, zero colored card stripes, zero hover-lift card bounces, zero arrows glued to CTA labels, zero middle-dot meta strings.
- Full `@media (prefers-reduced-motion: reduce)` and clean 2-column A4 `@media print` layout.
