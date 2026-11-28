"""End-to-end tests for reispaklijst.nl routes, packing engine, SEO, and eSIM proxy."""

from __future__ import annotations

import json

import httpx
from fastapi.testclient import TestClient

from reispaklijst.config import Settings
from reispaklijst.esim_client import EsimClient
from reispaklijst.main import create_app


def _make_client(
    *,
    esim_token: str = "",
    mock_transport: httpx.AsyncBaseTransport | None = None,
) -> TestClient:
    settings = Settings(
        site_url="https://reispaklijst.nl",
        esim_api_base_url="https://esimreisvergelijker.nl/api/v1",
        esim_api_token=esim_token,
        contact_email="",
    )
    esim = EsimClient(settings, transport=mock_transport)
    app = create_app(settings=settings, esim_client=esim)
    return TestClient(app)


def test_core_pages_and_head_requests():
    client = _make_client()
    for path in (
        "/",
        "/landen",
        "/paklijst/japan",
        "/paklijst/spanje",
        "/paklijst/zuid-afrika",
        "/paklijst/moldavie",
        "/paklijst/stijl/handbagage",
        "/paklijst/stijl/backpacken",
        "/route/zuidoost-azie",
        "/route/spanje-marokko",
        "/over",
        "/privacy",
        "/healthz",
        "/robots.txt",
        "/sitemap.xml",
    ):
        resp = client.get(path)
        assert resp.status_code == 200, f"GET {path} failed with {resp.status_code}"
        head = client.head(path)
        assert head.status_code == 200, f"HEAD {path} failed with {head.status_code}"


def test_trip_dossier_page_and_home_register():
    client = _make_client()

    home = client.get("/")
    assert home.status_code == 200
    assert "Vertrekregister" in home.text
    assert "Type A, B" in home.text
    assert "data-route-picker" in home.text

    empty_reis = client.get("/reis", follow_redirects=False)
    assert empty_reis.status_code == 302
    assert empty_reis.headers["location"] == "/"

    reis = client.get("/reis?route=TH:9,KH:4,VN:8&stijl=backpacken,strand&maand=11")
    assert reis.status_code == 200
    assert "noindex" in reis.text
    assert "Thailand" in reis.text
    assert "Cambodja" in reis.text
    assert "Vietnam" in reis.text
    assert "Route wijzigen op kaart" in reis.text
    assert "ssr-dossier-data" in reis.text

    head_reis = client.head("/reis?route=JP:14")
    assert head_reis.status_code == 200


def test_canonical_redirects_and_404():
    client = _make_client()
    r_www = client.get(
        "/paklijst/japan", headers={"host": "www.reispaklijst.nl"}, follow_redirects=False
    )
    assert r_www.status_code == 301
    assert r_www.headers["location"] == "https://reispaklijst.nl/paklijst/japan"

    r_slash = client.get("/paklijst/japan/", follow_redirects=False)
    assert r_slash.status_code == 301
    assert r_slash.headers["location"] == "/paklijst/japan"

    r_404 = client.get("/paklijst/bestaat-niet-land")
    assert r_404.status_code == 404
    assert "noindex" in r_404.text


def test_seo_sitemap_and_structured_data():
    client = _make_client()
    sm = client.get("/sitemap.xml")
    assert sm.status_code == 200
    assert "https://reispaklijst.nl/paklijst/japan" in sm.text
    assert "https://reispaklijst.nl/route/zuidoost-azie" in sm.text
    assert "https://reispaklijst.nl/paklijst/stijl/handbagage" in sm.text

    jp = client.get("/paklijst/japan").text
    assert 'rel="canonical" href="https://reispaklijst.nl/paklijst/japan"' in jp
    assert '"@type":"FAQPage"' in jp
    assert '"@type":"BreadcrumbList"' in jp
    assert "Type A, Type B" in jp


def test_world_and_trip_api_intelligence():
    client = _make_client()
    w = client.get("/api/world")
    assert w.status_code == 200
    w_data = w.json()
    assert len(w_data["shapes"]) > 200
    assert len(w_data["countries"]) > 200

    # Multi-country EU + Non-EU + Type M + handbagage
    r = client.get("/api/trip?route=ES:4,MA:6,ZA:10&stijl=roadtrip,strand&maand=10&handbagage=true")
    assert r.status_code == 200
    d = r.json()
    assert d["summary"]["country_count"] == 3
    assert d["summary"]["total_days"] == 20
    assert d["summary"]["eu_count"] == 1
    assert d["summary"]["non_eu_count"] == 2
    assert d["summary"]["adapter_needed"] is True

    all_item_ids = {it["id"] for cat in d["categories"] for it in cat["items"]}
    assert "elec-adapter-m" in all_item_ids
    assert "gez-zipzak" in all_item_ids
    assert "elec-esim" in all_item_ids

    insight_titles = " ".join(ins["title"] for ins in d["insights"])
    assert "EU-roaminggrens" in insight_titles
    assert "Type M" in insight_titles


def test_esim_proxy_with_mock_api_and_bundle_detection():
    token = "a" * 64
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.headers.get("authorization") == f"Bearer {token}"
        assert "dagen" in request.url.params
        assert request.url.params.get("sorteer") == "prijs"

        code = request.url.path.split("/")[-2].upper()
        payload = {
            "freshness": {
                "updated_at": "2026-11-28T03:35:00Z",
                "oldest_provider_at": "2026-11-28T03:30:00Z",
            },
            "country": {
                "code": code,
                "name": code,
                "slug": code.lower(),
                "url": f"https://esimreisvergelijker.nl/esim/{code.lower()}",
            },
            "filters": {"days": 10, "data_gb": 5, "unlimited": False, "sort": "price"},
            "plans": [
                {
                    "provider": {"slug": "airalo", "name": "Airalo"},
                    "name": f"{code} 5 GB 15 days",
                    "unlimited": False,
                    "data_mb": 5120,
                    "days": 15,
                    "price_eur": 7.5,
                    "price_converted": False,
                    "price_per_gb_eur": 1.5,
                    "vat": "included",
                    "has_5g": True,
                    "networks": [{"name": "AIS", "generation": "5G"}],
                    "url": "https://example.com/single",
                    "affiliate_url": None,
                    "compare_url": f"https://esimreisvergelijker.nl/esim/{code.lower()}",
                },
                {
                    "provider": {"slug": "gigsky", "name": "GigSky"},
                    "name": "Asia Pacific 5 GB 30 days",
                    "unlimited": False,
                    "data_mb": 5120,
                    "days": 30,
                    "price_eur": 11.99,
                    "price_converted": False,
                    "price_per_gb_eur": 2.4,
                    "vat": "included",
                    "bundle": {"name": "Asia Pacific", "countries": 22},
                    "url": "https://example.com/asia",
                    "affiliate_url": None,
                    "compare_url": f"https://esimreisvergelijker.nl/esim/{code.lower()}",
                },
            ],
        }
        return httpx.Response(
            200, content=json.dumps(payload), headers={"content-type": "application/json"}
        )

    client = _make_client(esim_token=token, mock_transport=httpx.MockTransport(handler))
    resp = client.get("/api/esim/trip?route=ES:5,TH:10,VN:8&verbruik=normaal")
    assert resp.status_code == 200
    data = resp.json()
    assert data["live"] is True
    assert len(data["eu_stops"]) == 1
    assert data["eu_stops"][0]["code"] == "ES"
    assert len(data["non_eu_stops"]) == 2
    # Should only call upstream for TH and VN (not ES!)
    assert len(calls) == 2
    # Should detect the shared Asia Pacific bundle covering both TH and VN
    assert len(data["multi_bundles"]) == 1
    assert data["multi_bundles"][0]["covers_all"] is True
    assert data["multi_bundles"][0]["bundle_name"] == "Asia Pacific"

    # Second call should hit the in-memory cache (still only 2 upstream calls!)
    resp2 = client.get("/api/esim/trip?route=ES:5,TH:10,VN:8&verbruik=normaal")
    assert resp2.status_code == 200
    assert len(calls) == 2
