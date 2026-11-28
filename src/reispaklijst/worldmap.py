"""World map geometry, continent zoom boxes, and geographic proximity."""

import json
from functools import lru_cache
from math import hypot
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
WORLD_MAP_PATH = DATA_DIR / "maps" / "_world.json"
STATIC_MAPS_DIR = Path(__file__).resolve().parent / "static" / "maps"

WORLD_MIN_VIEW = 0.2
WORLD_VIEW_MARGIN = 0.18
WORLD_WHOLE = (180, 110, 6040, 2944)

WORLD_PARTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "europa": ("Europa", ("PT", "IE", "FI", "GR", "CY", "UA")),
    "azie": ("Azië", ("TR", "JP", "ID", "KZ", "IN", "SA")),
    "afrika": ("Afrika", ("MA", "ZA", "SO", "SN", "EG", "MG")),
    "noord-amerika": ("Noord-Amerika", ("US", "MX", "PA", "CU", "BS")),
    "zuid-amerika": ("Zuid-Amerika", ("CO", "AR", "BR", "CL", "VE")),
    "oceanie": ("Oceanië", ("AU", "NZ", "FJ", "PG")),
}

REGION_MEMBERS: dict[str, frozenset[str]] = {
    "europa": frozenset(
        (
            "AD AL AT AX BA BE BG BY CH CY CZ DE DK EE ES FI FO FR GB GG GI GR HR HU IE IM IS IT "
            "JE LI LT LU LV MC MD ME MK MT NL NO PL PT RO RS RU SE SI SK SM UA VA XK"
        ).split()
    ),
    "azie": frozenset(
        (
            "AE AF AM AZ BD BH BN BT CN GE HK ID IL IN IQ IR JO JP KG KH KP KR KW KZ LA LB LK MM "
            "MN MO MV MY NP OM PH PK PS QA SA SG SY TH TJ TL TM TR TW UZ VN YE"
        ).split()
    ),
    "afrika": frozenset(
        (
            "AO BF BI BJ BW CD CF CG CI CM CV DJ DZ EG ER ET GA GH GM GN GQ GW KE KM LR LS LY MA "
            "MG ML MR MU MW MZ NA NE NG RE RW SC SD SH SL SN SO SS ST SZ TD TG TN TZ UG YT ZA ZM ZW"
        ).split()
    ),
    "noord-amerika": frozenset(
        (
            "AG AI AW BB BL BM BQ BS BZ CA CR CU CW DM DO GD GL GP GT HN HT JM KN KY LC MF MQ MS "
            "MX NI PA PM PR SV SX TC TT US VC VG VI"
        ).split()
    ),
    "zuid-amerika": frozenset("AR BO BR CL CO EC FK GF GY PE PY SR UY VE".split()),
    "oceanie": frozenset(
        "AS AU CK FJ FM GU KI MH MP NC NR NU NZ PF PG PW SB TO TV VU WF WS".split()
    ),
}


@lru_cache(maxsize=1)
def world_data() -> dict:
    data = json.loads(WORLD_MAP_PATH.read_text(encoding="utf-8"))
    data["by_code"] = {item["code"]: item for item in data["countries"]}
    return data


@lru_cache(maxsize=1)
def silhouette_codes() -> frozenset[str]:
    if not STATIC_MAPS_DIR.is_dir():
        return frozenset()
    return frozenset(p.stem.upper() for p in STATIC_MAPS_DIR.glob("*.svg"))


def has_silhouette(code: str) -> bool:
    return code.upper() in silhouette_codes()


def world_view(codes: list[str] | tuple[str, ...]) -> tuple[int, int, int, int]:
    data = world_data()
    boxes = [data["by_code"][c]["box"] for c in codes if c in data["by_code"]]
    if not boxes:
        return WORLD_WHOLE
    full_w, full_h = data["width"], data["height"]
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[2] for b in boxes)
    y1 = max(b[3] for b in boxes)
    width = (x1 - x0) * (1 + 2 * WORLD_VIEW_MARGIN)
    height = (y1 - y0) * (1 + 2 * WORLD_VIEW_MARGIN)
    width = max(width, height * full_w / full_h, full_w * WORLD_MIN_VIEW)
    width = min(width, full_w)
    height = width * full_h / full_w
    x = min(max((x0 + x1) / 2 - width / 2, 0), full_w - width)
    y = min(max((y0 + y1) / 2 - height / 2, 0), full_h - height)
    return round(x), round(y), round(width), round(height)


@lru_cache(maxsize=1)
def world_parts() -> list[dict]:
    parts = [{"slug": "wereld", "name": "Hele wereld", "box": list(WORLD_WHOLE)}]
    for slug, (name, edges) in WORLD_PARTS.items():
        parts.append({"slug": slug, "name": name, "box": list(world_view(edges))})
    return parts


def region_for_code(code: str) -> tuple[str, str]:
    upper = code.upper()
    for slug, members in REGION_MEMBERS.items():
        if upper in members:
            return slug, WORLD_PARTS[slug][0]
    return "wereld", "Overig"


@lru_cache(maxsize=1)
def _nearest_map() -> dict[str, tuple[str, ...]]:
    shapes = world_data()["countries"]
    return {
        s["code"]: tuple(
            o["code"]
            for o in sorted(
                (item for item in shapes if item is not s),
                key=lambda item, s=s: hypot(s["x"] - item["x"], s["y"] - item["y"]),
            )
        )
        for s in shapes
    }


def nearby_codes(code: str, limit: int = 8) -> list[str]:
    return list(_nearest_map().get(code.upper(), ())[:limit])
