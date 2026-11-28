# DESIGN.md — Reispaklijst.nl

Locked consumer-travel design system for `reispaklijst.nl`, built around the user's Stippl visual reference and audited for craft, legibility, and zero-friction route building.

## Visual Direction
**Warm, Modern Consumer Travel App** — airy pastel atmospheric hero canvas (`#fdf3f5` → `#f2f9f7`), floating pill navigation bar, deep pine-navy ink (`#132a3e`), vibrant travel emerald (`#10b981` / `#0d9468`) primary accent, editorial italic serif display pairing (`Instrument Serif` in emerald alongside `Plus Jakarta Sans` ExtraBold), crisp rounded cards with drawn SVG category icons, and an interactive split-screen hero + live world map so the packing list surfaces right at the fold.

## Color Tokens (`:root`)
- `--bg: #ffffff` / `--bg-soft: #f7f9fb` — Clean primary canvas
- `--hero-wash: linear-gradient(135deg, #fdf2f4 0%, #f5f9f8 58%, #eef7fb 100%)` — Soft airy hero atmosphere
- `--surface: #ffffff` — Elevated sheet & card surfaces
- `--ink: #132a3e` / `--ink-2: #4a5e72` / `--ink-3: #6c8094` — Friendly high-contrast pine-navy ink
- `--emerald: #10b981` / `--emerald-2: #0a8f63` / `--emerald-soft: #e6f8f1` / `--emerald-line: #a7e5ce` — Brand primary, selected map countries, primary buttons, serif italic accent
- `--amber-ink: #8a5000` / `--amber-bg: #fef6e4` / `--amber-line: #f3d598` — Action-required alerts (visas, plug adapters, border warnings)
- `--sea: #e5f3fa` / `--land: #ffffff` / `--coast: #9fc2d9` / `--land-hover: #cde8de` — Soft, friendly modern cartography

## Typography
- **UI & Display:** `Plus Jakarta Sans` (400, 500, 600, 700, 800) with `tabular-nums` for days, counts, and prices.
- **Editorial Accent:** `Instrument Serif` italic in `--emerald-2` for the hero's second display line ("Pak elke reis in minuten."), matching the user's Stippl reference.
