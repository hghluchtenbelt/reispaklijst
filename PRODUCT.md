# Product

<!-- impeccable:product-schema 1 -->

## Platform
web

## Stack
FastAPI with server-rendered Jinja2 templates, plain CSS, and one vanilla JS file (`static/app.js`). Natural Earth public-domain world map (`_world.json`) and country silhouettes (`static/maps/*.svg`). Deployed via Docker on self-hosted Coolify behind Cloudflare at `https://reispaklijst.nl`.

## Users
Dutch travelers preparing a trip (single country or multi-country route) who want everything they practically need around their trip in under 30 seconds — without creating an account, without a noisy trip planner, and without sifting through 10 generic blog articles.

## Product Purpose
Built around *"Ik ga op reis: dit is mijn reis."* The visitor enters one or more countries (via search or by clicking on a calm, guiding world map) and immediately receives:
1. A tailored, deduplicated, checkable packing list (persisted locally in browser, copyable & printable).
2. Practical per-country and cross-country travel facts and tips (Dutch plug compatibility, visa/ESTA/eTA rules for Dutch passports, tap water, cash/currency, driving rules, seasonal check).
3. Live eSIM advice powered server-side by `esimreisvergelijker.nl/api/v1` (with automatic EU-roaming detection and multi-country regional bundle matching).
4. A pre-departure timeline (4–6 weeks, 1–2 weeks, 1–2 days before departure).

## Positioning & Constraints
- Calm, uncluttered opening screen: entering countries must feel effortless and immediately clear.
- Every section below the fold must earn its space with real, distinct travel facts — never repetitive AI card grids with boilerplate text.
- Strong Dutch SEO across 236 `/paklijst/{slug}` country pages, 10 `/route/{slug}` multi-country pages, 8 `/paklijst/stijl/{slug}` pages, and `/landen`.
- Zero tracking cookies, zero accounts, fast SSR HTML.
