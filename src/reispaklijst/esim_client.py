"""Server-side client for the esimreisvergelijker.nl JSON API (/api/v1).

Follows docs/api.md:
- Bearer token stays strictly server-side (never exposed to browsers).
- Dutch host parameters: dagen, data, sorteer=prijs|per-gb.
- In-memory TTL cache (~1 hour) with last-good fallback on transient failures.
- Detects regional/global bundles that cover multiple non-EU stops on a route.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx

from reispaklijst.config import Settings
from reispaklijst.countries import Country

log = logging.getLogger(__name__)

CACHE_TTL_SECONDS = 3600
MAX_STALE_FALLBACK_SECONDS = 24 * 3600
REQUEST_TIMEOUT = 8.0

USAGE_MULTIPLIERS = {
    "licht": 0.25,  # Navigatie, WhatsApp, tickets (~0.25 GB/dag)
    "normaal": 0.5,  # Kaarten, foto's, socials, browsen (~0.5 GB/dag)
    "zwaar": 1.2,  # Video, hotspot, remote werken (~1.2 GB/dag)
}
DATA_TIERS_GB = (1, 3, 5, 10, 15, 20, 30, 50)


def recommend_data_gb(days: int, usage: str = "normaal") -> tuple[int | None, bool]:
    """Return (data_gb, unlimited) recommendation for a trip duration and usage profile."""
    if usage == "onbeperkt":
        return None, True
    rate = USAGE_MULTIPLIERS.get(usage, USAGE_MULTIPLIERS["normaal"])
    raw = max(1.0, days * rate)
    for tier in DATA_TIERS_GB:
        if raw <= tier:
            return tier, False
    return 50, False


def format_plan_data(plan: dict[str, Any]) -> str:
    if plan.get("unlimited"):
        return "Onbeperkt"
    mb = int(plan.get("data_mb") or 0)
    if mb >= 1024:
        gb = mb / 1024
        return f"{int(gb)} GB" if gb.is_integer() else f"{gb:.1f}".replace(".", ",") + " GB"
    return f"{mb} MB"


def format_plan_days(plan: dict[str, Any]) -> str:
    if plan.get("no_expiry"):
        return "Geen vervaldatum"
    days = int(plan.get("days") or 0)
    return "1 dag" if days == 1 else f"{days} dagen"


def format_eur(amount: float | None) -> str:
    if amount is None:
        return "–"
    return f"€ {amount:.2f}".replace(".", ",")


@dataclass
class _CacheEntry:
    fetched_at: float
    payload: dict[str, Any]


class EsimClient:
    def __init__(
        self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self.settings = settings
        self._transport = transport
        self._cache: dict[str, _CacheEntry] = {}

    @property
    def enabled(self) -> bool:
        return self.settings.has_esim_api

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.settings.esim_api_token}",
            "Accept": "application/json",
            "User-Agent": "reispaklijst.nl/1.0",
        }

    async def fetch_country_plans(
        self,
        code: str,
        *,
        days: int,
        data_gb: int | None,
        unlimited: bool = False,
        sort: str = "prijs",
    ) -> dict[str, Any] | None:
        if not self.enabled:
            return None

        params: dict[str, str] = {
            "dagen": str(max(1, min(365, days))),
            "sorteer": "per-gb" if sort == "per-gb" else "prijs",
        }
        if unlimited:
            params["data"] = "onbeperkt"
        elif data_gb is not None:
            params["data"] = str(max(1, min(500, data_gb)))

        url = f"{self.settings.esim_api_base_url}/countries/{code.lower()}/plans"
        cache_key = f"{url}?{params['dagen']}:{params.get('data', '')}:{params['sorteer']}"
        now = time.monotonic()
        cached = self._cache.get(cache_key)
        if cached and (now - cached.fetched_at) < CACHE_TTL_SECONDS:
            return cached.payload

        try:
            async with httpx.AsyncClient(
                timeout=REQUEST_TIMEOUT,
                follow_redirects=False,
                transport=self._transport,
            ) as client:
                resp = await client.get(url, params=params, headers=self._headers())
            if resp.status_code == 200:
                payload = resp.json()
                self._cache[cache_key] = _CacheEntry(fetched_at=now, payload=payload)
                return payload
            log.warning("eSIM API %s returned HTTP %s", url, resp.status_code)
        except Exception as exc:
            log.warning("eSIM API request failed for %s: %s", code, exc)

        if cached and (now - cached.fetched_at) < MAX_STALE_FALLBACK_SECONDS:
            return cached.payload
        return None

    async def build_trip_advice(
        self,
        stops: list[tuple[Country, int]],
        *,
        usage: str = "normaal",
    ) -> dict[str, Any]:
        """Build complete eSIM advice for a multi-country or single-country route."""
        eu_stops: list[dict[str, Any]] = []
        non_eu_stops: list[tuple[Country, int]] = []
        for country, days in stops:
            if country.eu_roaming:
                eu_stops.append(
                    {
                        "code": country.code,
                        "name": country.name,
                        "slug": country.slug,
                        "flag": country.flag,
                        "days": days,
                        "eu_roaming": True,
                        "compare_url": f"https://esimreisvergelijker.nl/esim/{country.slug}",
                    }
                )
            else:
                non_eu_stops.append((country, days))

        total_non_eu_days = sum(days for _, days in non_eu_stops)
        tasks = []
        stop_requests: list[tuple[Country, int, int | None, bool]] = []
        for country, days in non_eu_stops:
            gb, unl = recommend_data_gb(days, usage)
            stop_requests.append((country, days, gb, unl))
            tasks.append(
                self.fetch_country_plans(
                    country.code,
                    days=days,
                    data_gb=gb,
                    unlimited=unl,
                    sort="prijs",
                )
            )

        responses = await asyncio.gather(*tasks) if tasks else []

        country_results: list[dict[str, Any]] = []
        freshness_dates: list[str] = []
        # Track regional/global bundles that appear across multiple stops
        bundle_hits: dict[tuple[str, str], dict[str, Any]] = {}
        live_connected = False

        for (country, days, gb, unl), payload in zip(stop_requests, responses, strict=True):
            compare_url = f"https://esimreisvergelijker.nl/esim/{country.slug}"
            if payload and isinstance(payload.get("plans"), list):
                live_connected = True
                fresh = payload.get("freshness") or {}
                if fresh.get("updated_at"):
                    freshness_dates.append(fresh["updated_at"])
                raw_plans = payload["plans"]
                # Keep top 5 distinct providers/plans for crisp UI
                top_plans = []
                seen_providers: set[str] = set()
                for p in raw_plans:
                    pslug = (p.get("provider") or {}).get("slug", "")
                    is_bundle = bool(p.get("bundle"))
                    if is_bundle:
                        bname = p["bundle"].get("name", "")
                        key = (pslug, bname)
                        entry = bundle_hits.setdefault(
                            key,
                            {
                                "provider": p.get("provider") or {},
                                "bundle": p["bundle"],
                                "covered_codes": set(),
                                "covered_names": [],
                                "best_plan": p,
                            },
                        )
                        if country.code not in entry["covered_codes"]:
                            entry["covered_codes"].add(country.code)
                            entry["covered_names"].append(country.name)
                        if p.get("price_eur", 9999) < entry["best_plan"].get("price_eur", 9999):
                            entry["best_plan"] = p

                    if len(top_plans) < 5 and (pslug not in seen_providers or len(top_plans) < 2):
                        seen_providers.add(pslug)
                        top_plans.append(_shape_plan(p, compare_url))

                country_results.append(
                    {
                        "code": country.code,
                        "name": country.name,
                        "slug": country.slug,
                        "flag": country.flag,
                        "days": days,
                        "eu_roaming": False,
                        "recommended_gb": gb,
                        "recommended_unlimited": unl,
                        "recommended_label": "Onbeperkt" if unl else f"{gb} GB",
                        "plan_count": len(raw_plans),
                        "plans": top_plans,
                        "cheapest_eur": top_plans[0]["price_eur"] if top_plans else None,
                        "cheapest_label": top_plans[0]["price_label"] if top_plans else None,
                        "compare_url": compare_url,
                        "live": True,
                    }
                )
            else:
                country_results.append(
                    {
                        "code": country.code,
                        "name": country.name,
                        "slug": country.slug,
                        "flag": country.flag,
                        "days": days,
                        "eu_roaming": False,
                        "recommended_gb": gb,
                        "recommended_unlimited": unl,
                        "recommended_label": "Onbeperkt" if unl else f"{gb} GB",
                        "plan_count": 0,
                        "plans": [],
                        "cheapest_eur": None,
                        "cheapest_label": None,
                        "compare_url": compare_url,
                        "live": False,
                    }
                )

        # Find multi-country bundles covering >= 2 non-EU stops on this route
        multi_bundles: list[dict[str, Any]] = []
        if len(non_eu_stops) >= 2:
            for item in bundle_hits.values():
                if len(item["covered_codes"]) >= 2:
                    p = item["best_plan"]
                    multi_bundles.append(
                        {
                            "provider_name": item["provider"].get("name", ""),
                            "provider_slug": item["provider"].get("slug", ""),
                            "bundle_name": item["bundle"].get("name", ""),
                            "bundle_total_countries": item["bundle"].get("countries", 0),
                            "covers_count": len(item["covered_codes"]),
                            "covers_all": len(item["covered_codes"]) == len(non_eu_stops),
                            "covered_names": item["covered_names"],
                            "data_label": format_plan_data(p),
                            "days_label": format_plan_days(p),
                            "price_eur": p.get("price_eur"),
                            "price_label": format_eur(p.get("price_eur")),
                            "url": p.get("url"),
                            "compare_url": "https://esimreisvergelijker.nl",
                        }
                    )
            multi_bundles.sort(key=lambda b: (-b["covers_count"], b["price_eur"] or 9999))
            multi_bundles = multi_bundles[:3]

        # Calculate separate-eSIMs sum estimate
        separate_total = None
        if country_results and all(c["cheapest_eur"] is not None for c in country_results):
            separate_total = round(sum(c["cheapest_eur"] for c in country_results), 2)

        return {
            "usage": usage,
            "api_enabled": self.enabled,
            "live": live_connected,
            "updated_at": min(freshness_dates) if freshness_dates else None,
            "eu_stops": eu_stops,
            "non_eu_stops": country_results,
            "total_non_eu_days": total_non_eu_days,
            "separate_total_eur": separate_total,
            "separate_total_label": format_eur(separate_total)
            if separate_total is not None
            else None,
            "multi_bundles": multi_bundles,
            "source_url": "https://esimreisvergelijker.nl",
        }


def _shape_plan(plan: dict[str, Any], compare_url: str) -> dict[str, Any]:
    """Shape a raw esimreisvergelijker.nl plan object into clean Dutch UI fields."""
    # Per docs/api.md: use `url` until reispaklijst.nl is approved on affiliate networks
    outbound = plan.get("url") or compare_url
    vat = plan.get("vat")
    vat_label = "incl. btw" if vat in ("included", "added") else "btw niet bevestigd"
    networks = [n.get("name", "") for n in (plan.get("networks") or []) if n.get("name")][:3]
    per_unit = None
    if plan.get("price_per_gb_eur") is not None:
        per_unit = f"{format_eur(plan['price_per_gb_eur'])} / GB"
    elif plan.get("price_per_day_eur") is not None:
        per_unit = f"{format_eur(plan['price_per_day_eur'])} / dag"
    return {
        "provider_name": (plan.get("provider") or {}).get("name", "Onbekend"),
        "provider_slug": (plan.get("provider") or {}).get("slug", ""),
        "data_label": format_plan_data(plan),
        "days_label": format_plan_days(plan),
        "price_eur": plan.get("price_eur"),
        "price_label": format_eur(plan.get("price_eur")),
        "per_unit_label": per_unit,
        "has_5g": bool(plan.get("has_5g")),
        "networks": networks,
        "data_note": plan.get("data_note"),
        "provider_note": plan.get("provider_note"),
        "vat_label": vat_label,
        "bundle": plan.get("bundle"),
        "url": outbound,
        "compare_url": plan.get("compare_url") or compare_url,
    }
