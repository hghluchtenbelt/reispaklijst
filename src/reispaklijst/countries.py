"""Country index loaded from data/countries.json with Dutch names, slugs, and aliases."""

import json
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from reispaklijst.worldmap import has_silhouette, region_for_code

COUNTRIES_PATH = Path(__file__).resolve().parents[2] / "data" / "countries.json"

# Extra popular Dutch destination nicknames/islands mapped to ISO codes for instant search
EXTRA_ALIASES: dict[str, list[str]] = {
    "ID": ["Bali", "Java", "Lombok", "Sumatra", "Gili"],
    "US": ["Amerika", "USA", "VS", "New York", "Californië", "Florida", "Hawaii"],
    "GB": ["Engeland", "Schotland", "Wales", "Londen", "UK", "Groot-Brittannië"],
    "ES": [
        "Tenerife",
        "Gran Canaria",
        "Mallorca",
        "Ibiza",
        "Lanzarote",
        "Barcelona",
        "Canarische Eilanden",
    ],
    "GR": ["Kreta", "Rhodos", "Kos", "Santorini", "Zakynthos", "Corfu"],
    "PT": ["Madeira", "Azoren", "Algarve", "Lissabon", "Porto"],
    "IT": ["Sardinië", "Sicilië", "Toscane", "Rome", "Milaan", "Dolomieten"],
    "FR": ["Corsica", "Parijs", "Zuid-Frankrijk", "Alpen"],
    "TH": ["Bangkok", "Phuket", "Koh Samui", "Chiang Mai", "Krabi"],
    "JP": ["Tokio", "Tokyo", "Kyoto", "Osaka"],
    "AE": ["Dubai", "Abu Dhabi"],
    "TR": ["Istanbul", "Antalya", "Cappadocië"],
    "MA": ["Marrakech", "Marokko"],
    "ZA": ["Kaapstad", "Krugerpark"],
    "AU": ["Sydney", "Melbourne"],
    "NZ": ["Nieuw Zeeland", "Auckland"],
    "MX": ["Cancun", "Yucatan", "Playa del Carmen"],
    "VN": ["Hanoi", "Ho Chi Minh", "Saigon"],
    "HR": ["Dubrovnik", "Split", "Istrië"],
    "AT": ["Tirol", "Wenen", "Salzburg"],
    "CH": ["Zwitserland", "Zürich", "Alpen"],
    "NO": ["Lofoten", "Oslo", "Fjorden"],
    "IS": ["Reykjavik", "IJsland"],
    "CW": ["Curacao", "Willemstad"],
    "BQ": ["Bonaire", "Saba", "Sint Eustatius"],
    "AW": ["Aruba"],
    "EG": ["Hurghada", "Sharm el Sheikh", "Caïro"],
    "TZ": ["Zanzibar", "Serengeti", "Kilimanjaro"],
    "MV": ["Malediven"],
    "LK": ["Sri Lanka"],
    "KR": ["Seoul", "Korea"],
}


def fold(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in norm if not unicodedata.combining(ch)).lower().strip()


def flag_emoji(code: str) -> str:
    upper = code.upper()
    if len(upper) != 2 or not upper.isascii() or not upper.isalpha():
        return "🌍"
    return "".join(chr(0x1F1E6 + ord(ch) - ord("A")) for ch in upper)


@dataclass(frozen=True)
class Country:
    code: str
    code3: str
    name: str
    name_en: str
    slug: str
    aliases: tuple[str, ...]
    eu_roaming: bool
    region_slug: str
    region_name: str
    flag: str
    has_map: bool

    @property
    def search_text(self) -> str:
        parts = [self.name, self.name_en, self.code, self.slug, *self.aliases]
        return " ".join(fold(p) for p in parts if p)


class CountryIndex:
    def __init__(self, countries: list[Country], popular: list[str]) -> None:
        self.countries = tuple(sorted(countries, key=lambda c: fold(c.name)))
        self.by_code = {c.code: c for c in self.countries}
        self.by_slug = {c.slug: c for c in self.countries}
        self.popular = tuple(self.by_code[c] for c in popular if c in self.by_code)

    def get(self, code: str) -> Country | None:
        return self.by_code.get(code.upper())

    def get_by_slug(self, slug: str) -> Country | None:
        return self.by_slug.get(slug.lower().strip())

    def by_region(self) -> dict[str, list[Country]]:
        grouped: dict[str, list[Country]] = {}
        for c in self.countries:
            grouped.setdefault(c.region_slug, []).append(c)
        return grouped


@lru_cache(maxsize=1)
def load_countries() -> CountryIndex:
    raw = json.loads(COUNTRIES_PATH.read_text(encoding="utf-8"))
    countries: list[Country] = []
    for item in raw["countries"]:
        code = item["code"].upper()
        reg_slug, reg_name = region_for_code(code)
        aliases = list(item.get("aliases") or [])
        for extra in EXTRA_ALIASES.get(code, []):
            if extra not in aliases:
                aliases.append(extra)
        countries.append(
            Country(
                code=code,
                code3=item.get("code3", ""),
                name=item["name"],
                name_en=item.get("name_en", item["name"]),
                slug=item["slug"],
                aliases=tuple(aliases),
                eu_roaming=bool(item.get("eu_roaming", False)),
                region_slug=reg_slug,
                region_name=reg_name,
                flag=flag_emoji(code),
                has_map=has_silhouette(code),
            )
        )
    popular = raw.get(
        "popular", ["JP", "TH", "ID", "US", "ES", "IT", "FR", "GB", "MA", "ZA", "VN", "AU"]
    )
    return CountryIndex(countries, popular)
