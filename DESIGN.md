# Design System — Reispaklijst.nl

## Visual Direction: Jet-Age Atlas & Departure Register
The site adopts a calm, high-legibility travel wayfinding aesthetic derived directly from the **reispaklijst.nl** brand mark (folded royal-blue world map, white checkmark, orange departure paper plane, deep navy wordmark).

- **Opening experience (`/`):** Uncluttered, centered search + guiding interactive world map. Selecting countries reveals an ordered departure bar (`1 Thailand 9d`, `2 Cambodja 4d`, `3 Vietnam 8d`) with a primary action (**`Open mijn reisdossier →`**) that opens the dedicated `/reis` page rather than expanding content beneath the map.
- **Dedicated trip workspace (`/reis`):** Server-side rendered immediately with a compact SVG route preview, 4-column hairline-ruled diagnostic ledger, underline tabs (`Paklijst`, `Tips per land`, `eSIM-advies`, `Vóór vertrek`), and a 2-column hairline-ruled checklist.
- **Zero card grids:** Below-the-fold sections and SEO pages use 1px-ruled editorial registers (`Vertrekregister`), numbered itinerary ledgers (`Veelgekozen rondreizen`), and 2-column ruled style directories.

## Brand Palette (`src/reispaklijst/static/style.css`)
- **Canvas & Surfaces:** `#ffffff` (`--bg`), `#f7f9fc` (`--bg-paper`), `#eaf2fb` (`--bg-sea`)
- **Ink:** `#0d1b36` (`--ink`, deep logo navy), `#384a68` (`--ink-2`), `#5b6d8a` (`--ink-3`)
- **Rules:** `#dde5f0` (`--rule`), `#c0cfe2` (`--rule-strong`)
- **Brand Royal Blue:** `#1849d6` (`--brand`), `#1239ad` (`--brand-hover`), `#eef4ff` (`--brand-soft`)
- **Departure Orange Signal:** `#f06d14` (`--signal`, flight arcs & pins), `#b84805` (`--signal-ink`, WCAG AA text), `#fff4ec` (`--signal-soft`)
- **Confirmation Green:** `#0d7a56` (`--good`, EU-roaming / safe tap water), `#ecf8f3` (`--good-soft`)

## Typography
- **Display & Headings:** `Overpass` (600, 700, 800) — highway/airport wayfinding family
- **Body & Checklists:** `IBM Plex Sans` (400, 500, 600, 700)
- **Tabular Codes & Metadata:** `IBM Plex Mono` (400, 500) for ISO codes, day counts, prices, and indices

## Brand Assets
- `src/reispaklijst/static/logo-header.png` — Transparent Retina navbar lockup (folded map + `reispaklijst.nl`)
- `src/reispaklijst/static/logo-full.png` — Full transparent lockup with *"Klaar voor vertrek."* tagline (footer)
- `src/reispaklijst/static/favicon.svg` — Simplified vector icon of the folded blue map, checkmark, and orange paper plane
