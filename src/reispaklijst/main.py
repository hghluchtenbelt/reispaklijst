"""FastAPI web application for reispaklijst.nl."""

from __future__ import annotations

import hashlib
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from reispaklijst.config import Settings, load_settings
from reispaklijst.countries import Country, CountryIndex, load_countries
from reispaklijst.esim_client import EsimClient
from reispaklijst.packing import (
    CURATED_ROUTES,
    CURATED_ROUTES_BY_SLUG,
    PACKING_STYLES,
    PACKING_STYLES_BY_SLUG,
    STYLE_OPTIONS,
    build_trip_dossier,
)
from reispaklijst.seo import (
    breadcrumb_schema,
    country_faqs,
    faq_schema,
    jsonld_script,
    route_faqs,
    style_faqs,
    webapp_schema,
    website_schema,
)
from reispaklijst.travel_data import MONTH_NAMES_NL, MONTH_SHORT_NL, get_profile
from reispaklijst.worldmap import WORLD_WHOLE, nearby_codes, world_data, world_parts, world_view

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"


@lru_cache(maxsize=64)
def _file_hash(rel_path: str) -> str:
    p = STATIC_DIR / rel_path
    if not p.is_file():
        return "0"
    return hashlib.sha256(p.read_bytes()).hexdigest()[:10]


def asset_url(rel_path: str) -> str:
    return f"/static/{rel_path}?v={_file_hash(rel_path)}"


def parse_route_param(raw: str | None) -> list[tuple[str, int]]:
    """Parse ?route=TH:10,VN:7,KH:4 into [('TH', 10), ('VN', 7), ('KH', 4)]."""
    if not raw:
        return []
    stops: list[tuple[str, int]] = []
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        code, sep, days_str = chunk.partition(":")
        code = code.strip().upper()
        if len(code) != 2 or not code.isalpha():
            continue
        days = 7
        if sep and days_str.strip().isdigit():
            days = max(1, min(180, int(days_str.strip())))
        stops.append((code, days))
        if len(stops) >= 20:
            break
    return stops


def parse_styles_param(raw: str | None) -> list[str]:
    if not raw:
        return []
    allowed = {s["id"] for s in STYLE_OPTIONS}
    return [s.strip() for s in raw.split(",") if s.strip() in allowed]


def _short_visa_label(visa_action: str, eu_roaming: bool) -> str:
    if visa_action == "eta":
        return "Vooraf eTA / ESTA"
    if visa_action == "evisa":
        return "Vooraf e-visum"
    if visa_action == "voa":
        return "Visum bij aankomst"
    if visa_action == "check":
        return "Visum checken"
    if eu_roaming:
        return "Geen (EU / ID-kaart)"
    return "Visumvrij (paspoort)"


def _route_map_preview(codes: list[str]) -> dict[str, Any]:
    """Lightweight SVG slice of the world map cropped around the selected trip stops."""
    w = world_data()
    vb = list(world_view(codes))
    vx0, vy0, vw, vh = vb
    vx1, vy1 = vx0 + vw, vy0 + vh
    selected_set = set(codes)
    shapes_by_code = {sh["code"]: sh for sh in w["countries"]}

    visible_shapes = []
    for sh in w["countries"]:
        bx0, by0, bx1, by1 = sh["box"]
        if bx1 >= vx0 - 120 and bx0 <= vx1 + 120 and by1 >= vy0 - 120 and by0 <= vy1 + 120:
            visible_shapes.append(
                {
                    "code": sh["code"],
                    "d": sh["d"],
                    "selected": sh["code"] in selected_set,
                }
            )

    pts = []
    for idx, code in enumerate(codes, start=1):
        sh = shapes_by_code.get(code)
        if sh:
            pts.append({"order": idx, "code": code, "x": sh["x"], "y": sh["y"]})

    arcs = []
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        dist = ((b["x"] - a["x"]) ** 2 + (b["y"] - a["y"]) ** 2) ** 0.5
        lift = min(dist * 0.24, 300.0)
        mx = (a["x"] + b["x"]) / 2
        my = (a["y"] + b["y"]) / 2 - lift
        arcs.append(f"M {a['x']} {a['y']} Q {mx:.1f} {my:.1f} {b['x']} {b['y']}")

    return {
        "view_box": f"{vb[0]:.0f} {vb[1]:.0f} {vb[2]:.0f} {vb[3]:.0f}",
        "scale": vw / 360.0,
        "other": w["other"],
        "shapes": visible_shapes,
        "points": pts,
        "arcs": arcs,
    }


def _home_popular_rows(index: CountryIndex) -> list[dict[str, Any]]:
    """Curated, fact-rich departure register rows for the homepage."""
    showcase_codes = ["JP", "TH", "ID", "US", "ES", "MA", "ZA", "GB", "TR", "VN"]
    rows: list[dict[str, Any]] = []
    for code in showcase_codes:
        c = index.get(code)
        if not c:
            continue
        p = get_profile(c)
        plug_status = (
            "Adapter nodig"
            if p.adapter_needed
            else ("Meestal zonder" if p.partial_adapter else "NL-stekker past")
        )
        water_short = (
            "Drinkbaar"
            if p.water == "drinkbaar"
            else ("Wisselend" if p.water == "voorzichtig" else "Flessenwater")
        )
        plugs_compact = "Type " + ", ".join(p.plugs)
        rows.append(
            {
                "country": c,
                "profile": p,
                "plugs_compact": plugs_compact,
                "plug_status": plug_status,
                "visa_short": _short_visa_label(p.visa_action, c.eu_roaming),
                "water_short": water_short,
            }
        )
    return rows


def _home_route_rows(index: CountryIndex) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for r in CURATED_ROUTES[:5]:
        stop_details = []
        total_days = 0
        for code, days in r.stops:
            c = index.get(code)
            if c:
                stop_details.append({"code": code, "name": c.name, "days": days})
                total_days += days
        route_param = ",".join(f"{code}:{days}" for code, days in r.stops)
        qs = f"route={route_param}"
        if r.styles:
            qs += f"&stijl={','.join(r.styles)}"
        if r.best_month:
            qs += f"&maand={r.best_month}"
        rows.append(
            {
                "route": r,
                "stops": stop_details,
                "total_days": total_days,
                "dossier_url": f"/reis?{qs}",
                "seo_url": f"/route/{r.slug}",
            }
        )
    return rows


def _world_client_payload(index: CountryIndex) -> dict[str, Any]:
    """Compact JSON payload for the interactive world map & instant search."""
    w = world_data()
    countries_meta = []
    for c in index.countries:
        p = get_profile(c)
        countries_meta.append(
            {
                "code": c.code,
                "name": c.name,
                "slug": c.slug,
                "flag": c.flag,
                "region": c.region_name,
                "eu": c.eu_roaming,
                "adapter": p.adapter_needed,
                "plugs": list(p.plugs),
                "search": c.search_text,
                "aliases": list(c.aliases[:4]),
            }
        )
    return {
        "width": w["width"],
        "height": w["height"],
        "whole": list(WORLD_WHOLE),
        "other": w["other"],
        "shapes": w["countries"],
        "parts": world_parts(),
        "countries": countries_meta,
    }


def create_app(
    settings: Settings | None = None,
    esim_client: EsimClient | None = None,
) -> FastAPI:
    cfg = settings or load_settings()
    index = load_countries()
    esim = esim_client or EsimClient(cfg)

    app = FastAPI(title="Reispaklijst.nl", docs_url=None, redoc_url=None, openapi_url=None)
    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    templates.env.globals["asset_url"] = asset_url
    templates.env.globals["site_url"] = cfg.site_url
    templates.env.globals["months_nl"] = MONTH_NAMES_NL
    templates.env.globals["months_short_nl"] = MONTH_SHORT_NL
    templates.env.globals["style_options"] = STYLE_OPTIONS
    templates.env.globals["curated_routes"] = CURATED_ROUTES
    templates.env.globals["packing_styles"] = PACKING_STYLES
    templates.env.globals["jsonld_script"] = jsonld_script

    world_payload_cache = _world_client_payload(index)
    popular_rows_cache = _home_popular_rows(index)
    route_rows_cache = _home_route_rows(index)

    @app.middleware("http")
    async def canonical_host_and_headers(request: Request, call_next):
        host = (request.headers.get("host") or "").split(":")[0].lower()
        if host.startswith("www."):
            bare = host[4:]
            target = f"https://{bare}{request.url.path}"
            if request.url.query:
                target += f"?{request.url.query}"
            return RedirectResponse(target, status_code=301)

        path = request.url.path
        if path != "/" and path.endswith("/") and not path.startswith("/static/"):
            target = path.rstrip("/")
            if request.url.query:
                target += f"?{request.url.query}"
            return RedirectResponse(target, status_code=301)

        response = await call_next(request)
        if path.startswith("/static/"):
            if "v=" in request.url.query:
                response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            else:
                response.headers["Cache-Control"] = "public, max-age=3600"
        return response

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    # --- Ops & SEO routes ---
    @app.api_route("/healthz", methods=["GET", "HEAD"])
    async def healthz() -> PlainTextResponse:
        return PlainTextResponse("ok")

    @app.api_route("/robots.txt", methods=["GET", "HEAD"])
    async def robots_txt() -> PlainTextResponse:
        body = f"User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: {cfg.site_url}/sitemap.xml\n"
        return PlainTextResponse(body, headers={"Cache-Control": "public, max-age=86400"})

    @app.api_route("/sitemap.xml", methods=["GET", "HEAD"])
    async def sitemap_xml() -> Response:
        today = date.today().isoformat()
        urls: list[tuple[str, str, str]] = [
            ("/", "1.0", "weekly"),
            ("/landen", "0.9", "weekly"),
        ]
        for r in CURATED_ROUTES:
            urls.append((f"/route/{r.slug}", "0.85", "monthly"))
        for s in PACKING_STYLES:
            urls.append((f"/paklijst/stijl/{s.slug}", "0.85", "monthly"))
        for c in index.countries:
            prio = "0.8" if c in index.popular else "0.65"
            urls.append((f"/paklijst/{c.slug}", prio, "monthly"))
        urls.extend([("/over", "0.3", "yearly"), ("/privacy", "0.2", "yearly")])

        items = "\n".join(
            f"  <url><loc>{cfg.site_url}{path}</loc><lastmod>{today}</lastmod>"
            f"<changefreq>{freq}</changefreq><priority>{prio}</priority></url>"
            for path, prio, freq in urls
        )
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{items}\n"
            "</urlset>\n"
        )
        return Response(
            content=xml,
            media_type="application/xml; charset=utf-8",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    # --- JSON APIs (interactive frontend) ---
    @app.get("/api/world")
    async def api_world() -> JSONResponse:
        return JSONResponse(
            world_payload_cache,
            headers={"Cache-Control": "public, max-age=86400", "X-Robots-Tag": "noindex"},
        )

    @app.get("/api/trip")
    async def api_trip(
        route: str = Query(default=""),
        stijl: str = Query(default=""),
        maand: int | None = Query(default=None, ge=1, le=12),
        klimaat: str | None = Query(default=None),
        handbagage: bool = Query(default=False),
        gezelschap: str = Query(default="solo"),
    ) -> JSONResponse:
        stops = parse_route_param(route)
        styles = parse_styles_param(stijl)
        dossier = build_trip_dossier(
            index,
            stops,
            styles=styles,
            month=maand,
            climate_override=klimaat if klimaat in ("warm", "gemengd", "koud") else None,
            handbagage=handbagage,
            gezelschap=gezelschap if gezelschap in ("solo", "koppel", "gezin") else "solo",
        )
        return JSONResponse(
            dossier,
            headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"},
        )

    @app.get("/api/esim/trip")
    async def api_esim_trip(
        route: str = Query(default=""),
        verbruik: str = Query(default="normaal"),
    ) -> JSONResponse:
        stops_raw = parse_route_param(route)
        stops: list[tuple[Country, int]] = []
        seen: set[str] = set()
        for code, days in stops_raw:
            c = index.get(code)
            if c and c.code not in seen:
                seen.add(c.code)
                stops.append((c, days))
        usage = verbruik if verbruik in ("licht", "normaal", "zwaar", "onbeperkt") else "normaal"
        advice = await esim.build_trip_advice(stops, usage=usage)
        return JSONResponse(
            advice,
            headers={"Cache-Control": "private, max-age=600", "X-Robots-Tag": "noindex"},
        )

    # --- SSR Pages ---
    @app.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def home(
        request: Request,
        route: str | None = Query(default=None),
        stijl: str | None = Query(default=None),
        maand: int | None = Query(default=None),
        handbagage: bool = Query(default=False),
        gezelschap: str = Query(default="solo"),
        edit: bool = Query(default=False),
    ) -> HTMLResponse:
        stops = parse_route_param(route)
        styles = parse_styles_param(stijl)
        safe_month = maand if maand and 1 <= maand <= 12 else None
        initial_state = {
            "stops": [{"code": c, "days": d} for c, d in stops if index.get(c)],
            "styles": styles,
            "month": safe_month,
            "climate": "",
            "handbagage": handbagage,
            "gezelschap": gezelschap if gezelschap in ("solo", "koppel", "gezin") else "solo",
            "edit": edit,
        }
        return templates.TemplateResponse(
            request,
            "home.html",
            {
                "title": "Reispaklijst.nl — Ik ga op reis: route, paklijst, tips & eSIM in één klik",
                "description": "Voer je reis in op de wereldkaart en krijg direct je persoonlijke paklijst, praktische tips per land (stekker, visum, water, geld) en live eSIM-advies.",
                "canonical": f"{cfg.site_url}/",
                "popular_rows": popular_rows_cache,
                "route_rows": route_rows_cache,
                "initial_state": initial_state,
                "world_parts": world_parts(),
                "schemas": [website_schema(cfg.site_url), webapp_schema(cfg.site_url)],
            },
        )

    @app.api_route("/reis", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def trip_dossier_page(
        request: Request,
        route: str = Query(default=""),
        stijl: str | None = Query(default=None),
        maand: int | None = Query(default=None),
        handbagage: bool = Query(default=False),
        gezelschap: str = Query(default="solo"),
        verbruik: str = Query(default="normaal"),
    ) -> Response:
        stops_raw = parse_route_param(route)
        valid_pairs: list[tuple[Country, int]] = []
        seen: set[str] = set()
        for code, days in stops_raw:
            c = index.get(code)
            if c and c.code not in seen:
                seen.add(c.code)
                valid_pairs.append((c, days))

        if not valid_pairs:
            return RedirectResponse("/", status_code=302)

        styles = parse_styles_param(stijl)
        safe_month = maand if maand and 1 <= maand <= 12 else None
        safe_gez = gezelschap if gezelschap in ("solo", "koppel", "gezin") else "solo"
        safe_usage = (
            verbruik if verbruik in ("licht", "normaal", "zwaar", "onbeperkt") else "normaal"
        )

        dossier = build_trip_dossier(
            index,
            [(c.code, d) for c, d in valid_pairs],
            styles=styles,
            month=safe_month,
            handbagage=handbagage,
            gezelschap=safe_gez,
        )
        esim_advice = await esim.build_trip_advice(valid_pairs, usage=safe_usage)
        route_map = _route_map_preview([c.code for c, _ in valid_pairs])

        route_param = ",".join(f"{c.code}:{d}" for c, d in valid_pairs)
        edit_qs = f"route={route_param}&edit=1"
        if styles:
            edit_qs += f"&stijl={','.join(styles)}"
        if safe_month:
            edit_qs += f"&maand={safe_month}"
        if handbagage:
            edit_qs += "&handbagage=1"
        if safe_gez != "solo":
            edit_qs += f"&gezelschap={safe_gez}"

        names_str = " → ".join(c.name for c, _ in valid_pairs)
        initial_state = {
            "stops": [{"code": c.code, "days": d} for c, d in valid_pairs],
            "styles": styles,
            "month": safe_month,
            "handbagage": handbagage,
            "gezelschap": safe_gez,
            "usage": safe_usage,
        }

        return templates.TemplateResponse(
            request,
            "reis.html",
            {
                "title": f"Reisdossier {names_str} ({dossier['summary']['total_days']} dagen) | Reispaklijst.nl",
                "description": f"Persoonlijke paklijst, tips per land en eSIM-advies voor {names_str}.",
                "canonical": f"{cfg.site_url}/",
                "noindex": True,
                "dossier": dossier,
                "esim_advice": esim_advice,
                "route_map": route_map,
                "edit_route_url": f"/?{edit_qs}",
                "initial_state": initial_state,
                "schemas": [],
            },
        )

    @app.api_route("/paklijst/stijl/{slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def packing_style_page(request: Request, slug: str) -> HTMLResponse:
        style = PACKING_STYLES_BY_SLUG.get(slug.lower())
        if style is None:
            raise HTTPException(status_code=404, detail="Paklijst-stijl niet gevonden.")

        dossier = build_trip_dossier(
            index,
            list(style.sample_route),
            styles=[style.id],
            handbagage=style.default_handbagage,
            gezelschap=style.default_gezelschap,
        )
        faqs = style_faqs(style)
        route_param = ",".join(f"{c}:{d}" for c, d in style.sample_route)
        builder_url = f"/?route={route_param}&stijl={style.id}"
        if style.default_handbagage:
            builder_url += "&handbagage=1"
        if style.default_gezelschap != "solo":
            builder_url += f"&gezelschap={style.default_gezelschap}"

        return templates.TemplateResponse(
            request,
            "style.html",
            {
                "title": f"{style.seo_title} | Reispaklijst.nl",
                "description": style.seo_description,
                "canonical": f"{cfg.site_url}/paklijst/stijl/{style.slug}",
                "style": style,
                "dossier": dossier,
                "builder_url": builder_url,
                "faqs": faqs,
                "other_styles": [s for s in PACKING_STYLES if s.slug != style.slug],
                "schemas": [
                    breadcrumb_schema(
                        cfg.site_url,
                        [
                            ("Home", "/"),
                            (style.name, f"/paklijst/stijl/{style.slug}"),
                        ],
                    ),
                    faq_schema(faqs),
                ],
            },
        )

    @app.api_route("/paklijst/{slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def country_page(request: Request, slug: str) -> HTMLResponse:
        country = index.get_by_slug(slug)
        if country is None:
            raise HTTPException(status_code=404, detail="Land niet gevonden.")
        profile = get_profile(country)
        default_days = 14 if not country.eu_roaming else 7
        dossier = build_trip_dossier(index, [(country.code, default_days)])
        esim_advice = await esim.build_trip_advice([(country, default_days)], usage="normaal")
        nearby = [
            index.get(code)
            for code in nearby_codes(country.code, limit=12)
            if index.get(code) is not None
        ][:6]
        faqs = country_faqs(country, profile)
        initial_state = {
            "stops": [{"code": country.code, "days": default_days}],
            "styles": [],
            "month": None,
            "climate": "",
            "handbagage": False,
            "gezelschap": "solo",
        }
        return templates.TemplateResponse(
            request,
            "country.html",
            {
                "title": f"Paklijst {country.name}: wat neem je mee? Tips, stekker & eSIM | Reispaklijst.nl",
                "description": (
                    f"Complete paklijst voor {country.name}: stekker ({profile.plugs_label}), visum, kraanwater, "
                    f"beste reistijd ({profile.best_months_label}), slimme tips en direct eSIM-advies."
                ),
                "canonical": f"{cfg.site_url}/paklijst/{country.slug}",
                "country": country,
                "profile": profile,
                "default_days": default_days,
                "dossier": dossier,
                "esim_advice": esim_advice,
                "nearby": nearby,
                "faqs": faqs,
                "initial_state": initial_state,
                "schemas": [
                    breadcrumb_schema(
                        cfg.site_url,
                        [
                            ("Home", "/"),
                            ("Landen", "/landen"),
                            (f"Paklijst {country.name}", f"/paklijst/{country.slug}"),
                        ],
                    ),
                    faq_schema(faqs),
                ],
            },
        )

    @app.api_route("/route/{slug}", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def curated_route_page(request: Request, slug: str) -> HTMLResponse:
        route_obj = CURATED_ROUTES_BY_SLUG.get(slug.lower())
        if route_obj is None:
            raise HTTPException(status_code=404, detail="Route niet gevonden.")

        dossier = build_trip_dossier(
            index,
            list(route_obj.stops),
            styles=list(route_obj.styles),
            month=route_obj.best_month,
        )
        stop_pairs = [(index.get(code), days) for code, days in route_obj.stops]
        valid_pairs = [(c, d) for c, d in stop_pairs if c is not None]
        esim_advice = await esim.build_trip_advice(valid_pairs, usage="normaal")
        faqs = route_faqs(route_obj, [c.name for c, _ in valid_pairs])
        route_param = ",".join(f"{c.code}:{d}" for c, d in valid_pairs)
        stijl_param = ",".join(route_obj.styles)
        builder_url = f"/?route={route_param}"
        if stijl_param:
            builder_url += f"&stijl={stijl_param}"
        if route_obj.best_month:
            builder_url += f"&maand={route_obj.best_month}"

        initial_state = {
            "stops": [{"code": c.code, "days": d} for c, d in valid_pairs],
            "styles": list(route_obj.styles),
            "month": route_obj.best_month,
            "climate": "",
            "handbagage": False,
            "gezelschap": "solo",
        }
        view_box = world_view([c.code for c, _ in valid_pairs])

        return templates.TemplateResponse(
            request,
            "route.html",
            {
                "title": f"Paklijst {route_obj.title} + Tips & eSIM | Reispaklijst.nl",
                "description": route_obj.seo_description,
                "canonical": f"{cfg.site_url}/route/{route_obj.slug}",
                "route_obj": route_obj,
                "dossier": dossier,
                "esim_advice": esim_advice,
                "builder_url": builder_url,
                "initial_state": initial_state,
                "view_box": list(view_box),
                "faqs": faqs,
                "other_routes": [r for r in CURATED_ROUTES if r.slug != route_obj.slug][:6],
                "schemas": [
                    breadcrumb_schema(
                        cfg.site_url,
                        [
                            ("Home", "/"),
                            (route_obj.short_title, f"/route/{route_obj.slug}"),
                        ],
                    ),
                    faq_schema(faqs),
                ],
            },
        )

    @app.api_route("/landen", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def countries_directory(request: Request) -> HTMLResponse:
        grouped = index.by_region()
        region_order = [
            ("europa", "Europa"),
            ("azie", "Azië"),
            ("afrika", "Afrika"),
            ("noord-amerika", "Noord-Amerika & Caribisch gebied"),
            ("zuid-amerika", "Zuid-Amerika"),
            ("oceanie", "Oceanië"),
        ]
        sections = [
            {"slug": slug, "name": label, "countries": grouped.get(slug, [])}
            for slug, label in region_order
            if grouped.get(slug)
        ]
        return templates.TemplateResponse(
            request,
            "landen.html",
            {
                "title": "Alle landen: paklijst, stekker, visum & tips per land | Reispaklijst.nl",
                "description": f"Kies uit {len(index.countries)} landen en bekijk direct je persoonlijke paklijst, stopcontact, visumregels, kraanwater en eSIM-advies.",
                "canonical": f"{cfg.site_url}/landen",
                "sections": sections,
                "total_countries": len(index.countries),
                "schemas": [
                    breadcrumb_schema(cfg.site_url, [("Home", "/"), ("Alle landen", "/landen")])
                ],
            },
        )

    @app.api_route("/over", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def about_page(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "static_page.html",
            {
                "title": "Over Reispaklijst.nl",
                "description": "Waarom Reispaklijst.nl bestaat: voer je reis in en krijg direct alles wat je praktisch nodig hebt — zonder account en zonder gedoe.",
                "canonical": f"{cfg.site_url}/over",
                "heading": "Over Reispaklijst.nl",
                "page_kind": "over",
                "contact_email": cfg.contact_email,
                "schemas": [breadcrumb_schema(cfg.site_url, [("Home", "/"), ("Over", "/over")])],
            },
        )

    @app.api_route("/privacy", methods=["GET", "HEAD"], response_class=HTMLResponse)
    async def privacy_page(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "static_page.html",
            {
                "title": "Privacy | Reispaklijst.nl",
                "description": "Reispaklijst.nl gebruikt geen trackingcookies en geen accounts. Je paklijst blijft lokaal in je eigen browser.",
                "canonical": f"{cfg.site_url}/privacy",
                "heading": "Privacy",
                "page_kind": "privacy",
                "contact_email": cfg.contact_email,
                "schemas": [
                    breadcrumb_schema(cfg.site_url, [("Home", "/"), ("Privacy", "/privacy")])
                ],
            },
        )

    @app.exception_handler(404)
    async def not_found_handler(request: Request, exc: HTTPException):
        if request.url.path.startswith("/api/"):
            return JSONResponse({"error": "not_found", "message": str(exc.detail)}, status_code=404)
        return templates.TemplateResponse(
            request,
            "404.html",
            {
                "title": "Pagina niet gevonden | Reispaklijst.nl",
                "description": "Deze pagina bestaat niet. Ga terug naar de routebouwer op Reispaklijst.nl.",
                "canonical": f"{cfg.site_url}/",
                "noindex": True,
                "schemas": [],
            },
            status_code=404,
        )

    return app
