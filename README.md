# reispaklijst.nl

Nederlandstalige website rond het idee *"Ik ga op reis: dit is mijn reis"*. Geen uitgebreide reisplanner: de gebruiker klikt zijn landen aan op de interactieve wereldkaart (of zoekt ze direct op) en krijgt binnen seconden alles wat hij praktisch nodig heeft:

- **Interactieve reisroute op wereldkaart** (Natural Earth, 236 landen): klik om toe te voegen, geanimeerde route-bogen, volgorde verslepen, dagen per land, continent-zoom en deelbare URL.
- **Slimme paklijst**: automatisch afgestemd op alle landen op je route, reisduur, reisstijl (backpacken, stedentrip, strand, wandelen, roadtrip, wintersport, zaken), gezelschap, vertrekmaand en *alleen handbagage* — inclusief lokale opslag, eigen items, WhatsApp-kopie en 2-koloms print/PDF-layout.
- **Praktische tips per land & per reis**: stopcontact/adaptercheck (NL Type C/F), visum/ESTA/eTA-regels voor Nederlandse paspoorten, kraanwater, valuta, beste reistijd en route-overkoepelende waarschuwingen.
- **Live eSIM-advies**: gekoppeld aan de server-side JSON API van [esimreisvergelijker.nl](https://esimreisvergelijker.nl) (`/api/v1`), inclusief EU-roamingcheck en regionale bundels voor meerlandenreizen.
- **SEO-klaar**: volledig server-side gerenderde landingspagina's voor alle 230+ landen (`/paklijst/{slug}`), 10 populaire rondreizen (`/route/{slug}`), 8 paklijst-stijlen (`/paklijst/stijl/{slug}`), JSON-LD (`WebSite`, `WebApplication`, `BreadcrumbList`, `FAQPage`) en dynamische `sitemap.xml`.

## Lokaal draaien

Vereist Python 3.12 en [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run uvicorn reispaklijst.main:create_app --factory --reload
```

Open daarna http://127.0.0.1:8000.

### Omgevingsvariabelen

Zie `.env.example`:
- `ESIM_API_TOKEN` — bearer token (min. 32 tekens) voor `https://esimreisvergelijker.nl/api/v1` (server-side only).
- `ESIM_API_BASE_URL` — standaard `https://esimreisvergelijker.nl/api/v1`.
- `SITE_URL` — standaard `https://reispaklijst.nl`.

## Checks

```bash
uv run ruff check .
uv run pytest
```
