# Design System — Reispaklijst.nl

## Visual World: Dutch Aviation Ticket Wallet & Midnight Cartographic Atlas
A tactile, high-contrast travel identity built directly from the **reispaklijst.nl** folded-map and orange paper-plane brand mark — combining warm printed ticket cardstock, deep cockpit navy departure boards, perforated multi-country boarding-pass stubs, and a glowing midnight-ocean interactive world map.

## Committed 3-Surface Palette (`src/reispaklijst/static/style.css`)
- **Warm Ticket Stock & Paper:** `#f2efe8` (`--stock`), `#e8e3d8` (`--stock-deep`), `#ffffff` (`--paper`), `#faf8f4` (`--paper-tint`)
- **Deep Cockpit Navy & Midnight Atlas:** `#0c1a36` (`--navy`), `#13284d` (`--navy-mid`), `#0d2144` (`--atlas-sea`), `#e2e8f2` (`--atlas-land`)
- **Royal / Sky Blue:** `#1849d6` (`--brand`), `#1c7ff5` (`--atlas-selected`), `#6cb4ff` (`--brand-sky`)
- **Departure Orange Signal:** `#f06d14` (`--signal`), `#ff8c3a` (`--signal-on-dark`), `#b84805` (`--signal-ink`)
- **Confirmation Emerald:** `#0c7b56` (`--good`), `#3ce3a6` (`--good-on-dark`)

## Typography
- **Display & Boarding Codes:** `Barlow Condensed` (600, 700, 800)
- **Body & UI:** `Archivo` (400, 500, 600, 700)
- **Departure Readouts & Metadata:** `Azeret Mono` (400, 500, 600)

## Signature Components & Flow
1. **Opening (`/`):** Crisp white header with transparent `logo-header.png`, warm cardstock hero, instant search, and a full-width Midnight Atlas with cartographic graticule lines, luminous royal-blue selected countries, and departure-orange flight arcs. Selecting countries reveals a deep-navy boarding bar with a vivid orange CTA navigating to `/reis`.
2. **Departure Board (`Vertrekbord`):** Deep-navy split-flap inspired table displaying real plug, visa (NL), tap water, and EU-roaming/eSIM status per destination.
3. **Boarding-Pass Stubs (`Klaarstaande rondreizen`):** Tactile tickets with perforated side notches, IATA-style country codes connected by dashed orange paper-plane flight paths, and direct links to `/reis`.
4. **Baggage Tags (`Bagagelabels`):** Punched-eyelet travel-style tags linking to tailored packing checklists.
5. **Dedicated Trip Wallet (`/reis`):** Deep-navy hero with SSR mini route map, 4-column coupon diagnostic strip, and warm-stock packing sheet, country dossiers, live `esimreisvergelijker.nl` eSIM advice, and pre-departure timeline.
