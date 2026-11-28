"""Smart packing list synthesizer, route intelligence, pre-departure timeline,
curated multi-country routes, and SEO packing style presets.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from reispaklijst.countries import Country, CountryIndex
from reispaklijst.travel_data import (
    MONTH_NAMES_NL,
    MONTH_SHORT_NL,
    NL_COMPATIBLE_PLUGS,
    CountryProfile,
    get_profile,
)


@dataclass(frozen=True)
class PackingStyle:
    slug: str
    id: str
    name: str
    short: str
    seo_title: str
    seo_description: str
    intro: str
    default_days: int
    default_handbagage: bool
    default_gezelschap: str
    sample_route: tuple[tuple[str, int], ...]


PACKING_STYLES: tuple[PackingStyle, ...] = (
    PackingStyle(
        slug="handbagage",
        id="stedentrip",
        name="Alleen handbagage",
        short="Handbagage",
        seo_title="Paklijst alleen handbagage: slim & licht inpakken zonder stress",
        seo_description="Complete Nederlandse paklijst voor reizen met alleen handbagage. Inclusief 100ml-regels, slimme laagjes en directe checklist voor jouw bestemming.",
        intro="Met alleen handbagage bespaar je bagagekosten én loop je direct langs de bagageband. Deze paklijst houdt rekening met de 100ml-vloeistoffenregel, lichtgewicht spullen en slimme laagjes.",
        default_days=5,
        default_handbagage=True,
        default_gezelschap="solo",
        sample_route=(("PT", 5),),
    ),
    PackingStyle(
        slug="backpacken",
        id="backpacken",
        name="Backpacken & rondreis",
        short="Backpacken",
        seo_title="Paklijst backpacken: alles wat je nodig hebt (en niets te veel)",
        seo_description="De ultieme Nederlandse backpack-paklijst voor korte en lange rondreizen. Automatisch afgestemd op jouw landen, route, klimaat en reisduur.",
        intro="Bij backpacken telt elke kilo. Deze lijst richt zich op lichtgewicht, sneldrogende kleding, handige hostels-essentials (hangslot, oordopjes, lakenzak) en multi-inzetbare spullen.",
        default_days=21,
        default_handbagage=False,
        default_gezelschap="solo",
        sample_route=(("TH", 10), ("VN", 11)),
    ),
    PackingStyle(
        slug="zonvakantie",
        id="strand",
        name="Zonvakantie & strand",
        short="Strand & zon",
        seo_title="Paklijst zonvakantie & strand: compleet afvinklijstje",
        seo_description="Ga je op zonvakantie? Stel in seconden je persoonlijke strand-paklijst samen met zonnebescherming, zwemspullen, tips per land en eSIM-advies.",
        intro="Van zonnebrand en microvezel strandlaken tot waterschoenen en aftersun: alles voor een ontspannen zon- en strandvakantie, direct afgestemd op jouw bestemming.",
        default_days=8,
        default_handbagage=False,
        default_gezelschap="koppel",
        sample_route=(("ES", 8),),
    ),
    PackingStyle(
        slug="stedentrip",
        id="stedentrip",
        name="Stedentrip",
        short="Stedentrip",
        seo_title="Paklijst stedentrip: compacte checklist voor 2 tot 5 dagen",
        seo_description="Compacte paklijst voor je stedentrip. Comfortabele wandelschoenen, powerbank, dagrugzak en landspecifieke tips voor OV, stekkers en roaming.",
        intro="Op een stedentrip maak je ongemerkt 15.000+ stappen per dag. Deze compacte paklijst focust op comfortabele schoenen, slimme laagjes en een lichte dagtas.",
        default_days=4,
        default_handbagage=True,
        default_gezelschap="koppel",
        sample_route=(("IT", 4),),
    ),
    PackingStyle(
        slug="wandelen",
        id="wandelen",
        name="Natuur & wandelen",
        short="Natuur & wandelen",
        seo_title="Paklijst wandelvakantie & outdoor: slim inpakken voor elke tocht",
        seo_description="Complete paklijst voor wandelen, hiken en natuurreizen. Van wandelschoenen en blarenpleisters tot lagenkleding, waterfles en noodset.",
        intro="Of je nu dagtochten maakt in de Alpen of door nationale parken trekt: goede schoenen, ademende laagjes, regenbescherming en voetverzorging maken het verschil.",
        default_days=10,
        default_handbagage=False,
        default_gezelschap="koppel",
        sample_route=(("AT", 10),),
    ),
    PackingStyle(
        slug="roadtrip",
        id="roadtrip",
        name="Roadtrip & autovakantie",
        short="Roadtrip / auto",
        seo_title="Paklijst roadtrip & autovakantie: onmisbare checklist voor onderweg",
        seo_description="Ga je met de auto of camper op pad? Check je rijbewijs, tol, autolader, zonnebril en alle landspecifieke verkeersregels in één overzicht.",
        intro="Voor een roadtrip heb je net andere dingen nodig: een telefoonhouder, USB-autolader, zonnebril voor achter het stuur, offline kaarten en eventueel een internationaal rijbewijs of milieusticker.",
        default_days=14,
        default_handbagage=False,
        default_gezelschap="koppel",
        sample_route=(("US", 14),),
    ),
    PackingStyle(
        slug="wintersport",
        id="wintersport",
        name="Wintersport & kou",
        short="Wintersport",
        seo_title="Paklijst wintersport: complete checklist voor skiën & snowboarden",
        seo_description="Niets vergeten op wintersport! Van thermokleding, skibril en helm tot zonnebrand voor de piste, sneeuwkettingen en tolvignet.",
        intro="Op de piste ben je urenlang blootgesteld aan kou, wind en felle zon. Deze paklijst dekt het 3-lagensysteem, piste-bescherming en praktische autospullen voor de Alpen.",
        default_days=7,
        default_handbagage=False,
        default_gezelschap="koppel",
        sample_route=(("AT", 7),),
    ),
    PackingStyle(
        slug="met-kinderen",
        id="strand",
        name="Vakantie met kinderen",
        short="Met kinderen",
        seo_title="Paklijst vakantie met kinderen: ontspannen op reis als gezin",
        seo_description="Complete gezins-paklijst voor vakantie met kinderen. Inclusief paspoort-toestemming, vermaak voor onderweg, kinder-EHBO en zonbescherming.",
        intro="Reizen met kinderen vraagt om net wat extra voorbereiding: van het officiële toestemmingsformulier (als één ouder reist) tot vermaak in het vliegtuig, extra setjes kleding en kinder-EHBO.",
        default_days=10,
        default_handbagage=False,
        default_gezelschap="gezin",
        sample_route=(("FR", 10),),
    ),
)

PACKING_STYLES_BY_SLUG = {s.slug: s for s in PACKING_STYLES}


@dataclass(frozen=True)
class CuratedRoute:
    slug: str
    title: str
    short_title: str
    tagline: str
    seo_description: str
    stops: tuple[tuple[str, int], ...]
    styles: tuple[str, ...]
    best_month: int | None
    highlights: tuple[str, ...]


CURATED_ROUTES: tuple[CuratedRoute, ...] = (
    CuratedRoute(
        slug="zuidoost-azie",
        title="Rondreis Zuidoost-Azië: Thailand, Cambodja & Vietnam",
        short_title="Zuidoost-Azië",
        tagline="3 weken langs tempels, streetfood en tropische kusten",
        seo_description="Complete paklijst, praktische tips, visumregels en eSIM-advies voor een rondreis door Thailand, Cambodja en Vietnam.",
        stops=(("TH", 9), ("KH", 4), ("VN", 8)),
        styles=("backpacken", "strand"),
        best_month=11,
        highlights=(
            "Let op 3 verschillende visumregels: Thailand (visumvrij + TDAC), Cambodja (VOA/e-visum) en Vietnam (vooraf e-visum!).",
            "Eén regionale Azië-eSIM bespaart je gedoe bij elke grensovergang.",
            "In Noord-Vietnam kan het in de winter fris zijn ondanks tropische hitte in Bangkok.",
        ),
    ),
    CuratedRoute(
        slug="japan-zuid-korea",
        title="Rondreis Japan & Zuid-Korea",
        short_title="Japan & Zuid-Korea",
        tagline="2,5 week vol cultuur, treinen, neonsteden en natuur",
        seo_description="Paklijst, stekker-check, vervoer-apps en eSIM-advies voor een combinatiereis door Japan en Zuid-Korea.",
        stops=(("JP", 12), ("KR", 6)),
        styles=("stedentrip", "wandelen"),
        best_month=4,
        highlights=(
            "Japan gebruikt Type A/B (100V), Zuid-Korea Type C/F (220V) — je hebt dus alleen voor Japan een adapter nodig.",
            "Zet Suica in Apple Wallet (Japan) en download Naver Map (Zuid-Korea) vóór vertrek.",
        ),
    ),
    CuratedRoute(
        slug="indonesie-singapore",
        title="Rondreis Singapore & Indonesië (Bali / Java)",
        short_title="Singapore & Bali",
        tagline="Metropool combineren met vulkanen, rijstvelden en stranden",
        seo_description="Alles voor je reis naar Singapore en Indonesië: paklijst, e-VOA, stekkers (Type G vs C/F) en eSIM-vergelijking.",
        stops=(("SG", 3), ("ID", 14)),
        styles=("strand", "backpacken"),
        best_month=7,
        highlights=(
            "Singapore gebruikt Britse Type G-stekkers, Indonesië gewoon Nederlandse Type C/F.",
            "Vul zowel de SG Arrival Card als de Indonesische e-VOA vooraf online in.",
        ),
    ),
    CuratedRoute(
        slug="zuid-afrika-namibie",
        title="Roadtrip Zuid-Afrika & Namibië",
        short_title="Zuid-Afrika & Namibië",
        tagline="Safari, woestijn en indrukwekkende kustroutes",
        seo_description="Paklijst en reisvoorbereiding voor een roadtrip door Zuid-Afrika en Namibië: Type M-stekker, visum, paspoortpagina's en eSIM.",
        stops=(("ZA", 12), ("NA", 10)),
        styles=("roadtrip", "wandelen"),
        best_month=9,
        highlights=(
            "Beide landen gebruiken Type M-stopcontacten — neem een specifieke Zuid-Afrika-adapter mee!",
            "Zorg voor minstens 4 lege visumpagina's in je paspoort voor beide grenspassages.",
        ),
    ),
    CuratedRoute(
        slug="vs-canada",
        title="Roadtrip VS & Canada",
        short_title="VS & Canada",
        tagline="Nationale parken, kustwegen en grote steden",
        seo_description="Paklijst, ESTA + eTA checklist, Type A/B-stekker en eSIM-advies voor een roadtrip door Amerika en Canada.",
        stops=(("US", 14), ("CA", 7)),
        styles=("roadtrip", "wandelen"),
        best_month=6,
        highlights=(
            "Vergeet zowel ESTA (VS) als eTA (Canada) niet aan te vragen als je vliegt.",
            "Beide landen gebruiken Type A/B (120V) en vereisen een echte creditcard voor autohuur.",
        ),
    ),
    CuratedRoute(
        slug="interrail-europa",
        title="Interrail West-Europa: Frankrijk, Zwitserland & Italië",
        short_title="Interrail Europa",
        tagline="Met de trein langs Alpenpassen, meren en Italiaanse steden",
        seo_description="Paklijst en slimme tips voor een treinreis door Frankrijk, Zwitserland en Italië — inclusief roamingwaarschuwing voor Zwitserland.",
        stops=(("FR", 4), ("CH", 4), ("IT", 6)),
        styles=("stedentrip", "backpacken"),
        best_month=6,
        highlights=(
            "Pas op in Zwitserland: in tegenstelling tot Frankrijk en Italië geldt daar bij veel NL-providers GEEN gratis EU-roaming!",
            "Reis licht (rugzak/handbagage) voor soepele overstappen op drukke stations.",
        ),
    ),
    CuratedRoute(
        slug="australie-nieuw-zeeland",
        title="Rondreis Australië & Nieuw-Zeeland",
        short_title="Australië & NZ",
        tagline="Ultieme roadtrip langs stranden, fjorden en outback",
        seo_description="Complete paklijst voor Australië en Nieuw-Zeeland: eVisitor + NZeTA, Type I-stekker, strenge douaneregels en eSIM-advies.",
        stops=(("AU", 16), ("NZ", 14)),
        styles=("roadtrip", "wandelen"),
        best_month=1,
        highlights=(
            "Beide landen vragen vooraf een elektronische reistoestemming (eVisitor + NZeTA) en hebben extreem strenge bioveiligheidscontroles.",
            "Eén Type I-stekkeradapter werkt in zowel Australië als Nieuw-Zeeland.",
        ),
    ),
    CuratedRoute(
        slug="peru-bolivia",
        title="Rondreis Peru & Bolivia",
        short_title="Peru & Bolivia",
        tagline="Andes, Machu Picchu en de zoutvlaktes van Uyuni",
        seo_description="Paklijst voor Peru en Bolivia: hoogteziekte, koude nachten op 3.800m, cash-tips en eSIM-advies.",
        stops=(("PE", 14), ("BO", 7)),
        styles=("backpacken", "wandelen"),
        best_month=7,
        highlights=(
            "Pak warme lagen (thermokleding, muts, fleece) voor ijskoude nachten op de hoogvlakte.",
            "Plan acclimatisatiedagen in Cusco vóór zware wandelingen of de oversteek naar Bolivia.",
        ),
    ),
    CuratedRoute(
        slug="scandinavie-roadtrip",
        title="Roadtrip Scandinavië: Denemarken, Noorwegen & Zweden",
        short_title="Scandinavië",
        tagline="Fjorden, meren, allemansrecht en eindeloze zomerdagen",
        seo_description="Paklijst voor een roadtrip door Denemarken, Noorwegen en Zweden: cashless reizen, tolwegen, muggenspray en EU-roaming.",
        stops=(("DK", 2), ("NO", 9), ("SE", 5)),
        styles=("roadtrip", "wandelen"),
        best_month=7,
        highlights=(
            "Je Nederlandse mobiele bundel werkt in alle drie de landen zonder extra kosten (EU/EER).",
            "Neem een slaapmasker mee voor lichte zomernachten en winddichte regenkleding voor de fjorden.",
        ),
    ),
    CuratedRoute(
        slug="spanje-marokko",
        title="Rondreis Spanje & Marokko",
        short_title="Spanje & Marokko",
        tagline="Andalusië combineren met Marrakech en het Atlasgebergte",
        seo_description="Paklijst en slimme tips voor Spanje & Marokko: van EU-roaming naar buiten-EU, paspoortplicht en dirhams.",
        stops=(("ES", 5), ("MA", 8)),
        styles=("stedentrip", "backpacken"),
        best_month=4,
        highlights=(
            "In Spanje werkt EU-roaming en volstaat een ID-kaart; voor Marokko heb je verplicht een paspoort én een eSIM nodig!",
            "Gelukkig passen je Nederlandse stekkers in beide landen zonder adapter.",
        ),
    ),
)

CURATED_ROUTES_BY_SLUG = {r.slug: r for r in CURATED_ROUTES}


STYLE_OPTIONS: tuple[dict[str, str], ...] = (
    {"id": "backpacken", "label": "Backpacken"},
    {"id": "stedentrip", "label": "Stedentrip"},
    {"id": "strand", "label": "Strand & zon"},
    {"id": "wandelen", "label": "Natuur & wandelen"},
    {"id": "roadtrip", "label": "Roadtrip / auto"},
    {"id": "wintersport", "label": "Wintersport"},
    {"id": "zaken", "label": "Zaken / werken"},
)


def _qty_clothes(total_days: int, handbagage: bool) -> dict[str, int]:
    """Sensible packing counts that cap around 7-10 days (laundry assumption for longer trips)."""
    effective = min(total_days, 7 if handbagage else 10)
    return {
        "underwear": min(effective + 1, 10 if not handbagage else 7),
        "shirts": max(2, min(effective, 8 if not handbagage else 5)),
        "bottoms": 2 if total_days <= 5 else (3 if not handbagage else 2),
        "sweaters": 1 if handbagage else (2 if total_days >= 6 else 1),
    }


def _route_climate_summary(
    stops: list[tuple[Country, int, CountryProfile]],
    climate_override: str | None,
) -> tuple[bool, bool, bool]:
    """Return (has_warm, has_cold, has_rain) across the route."""
    if climate_override == "warm":
        return True, False, False
    if climate_override == "koud":
        return False, True, True
    if climate_override == "gemengd":
        return True, True, True

    climates = {p.climate for _, _, p in stops}
    flags = set().union(*(p.flags for _, _, p in stops)) if stops else set()
    has_warm = bool(climates & {"tropisch", "mediterraan", "woestijn", "gevarieerd"})
    has_cold = bool(
        (climates & {"koud", "gevarieerd"}) or ("cold_nights" in flags) or ("altitude" in flags)
    )
    has_rain = bool("rain_heavy" in flags or "gematigd" in climates or "tropisch" in climates)
    if not has_warm and not has_cold:
        has_warm = True
    return has_warm, has_cold, has_rain


def build_trip_dossier(
    index: CountryIndex,
    stops_raw: list[tuple[str, int]],
    *,
    styles: list[str] | None = None,
    month: int | None = None,
    climate_override: str | None = None,
    handbagage: bool = False,
    gezelschap: str = "solo",
) -> dict[str, Any]:
    """Synthesize everything a traveler needs around their route."""
    styles_set = set(styles or [])
    stops: list[tuple[Country, int, CountryProfile]] = []
    seen: set[str] = set()
    for code, days in stops_raw:
        c = index.get(code)
        if c and c.code not in seen:
            seen.add(c.code)
            clamped_days = max(1, min(180, int(days)))
            stops.append((c, clamped_days, get_profile(c)))

    total_days = sum(d for _, d, _ in stops)
    eu_countries = [c for c, _, _ in stops if c.eu_roaming]
    non_eu_countries = [c for c, _, _ in stops if not c.eu_roaming]

    # Collect aggregated flags & country attribution
    flag_countries: dict[str, list[str]] = {}
    adapter_countries: list[str] = []
    partial_adapter_countries: list[str] = []
    type_m_countries: list[str] = []
    non_nl_plugs: set[str] = set()
    visa_eta_countries: list[str] = []
    visa_evisa_countries: list[str] = []
    visa_voa_countries: list[str] = []
    visa_check_countries: list[str] = []
    bad_water_countries: list[str] = []
    idp_countries: list[str] = []
    left_driving_countries: list[str] = []
    currencies: list[str] = []

    for c, _days, p in stops:
        for fl in p.flags:
            flag_countries.setdefault(fl, []).append(c.name)
        if p.adapter_needed:
            adapter_countries.append(c.name)
        elif p.partial_adapter:
            partial_adapter_countries.append(c.name)
        for plug in p.plugs:
            if plug not in NL_COMPATIBLE_PLUGS:
                non_nl_plugs.add(plug)
        if "M" in p.plugs:
            type_m_countries.append(c.name)
        if p.visa_action == "eta":
            visa_eta_countries.append(c.name)
        elif p.visa_action == "evisa":
            visa_evisa_countries.append(c.name)
        elif p.visa_action == "voa":
            visa_voa_countries.append(c.name)
        elif p.visa_action == "check":
            visa_check_countries.append(c.name)
        if p.water == "niet_drinkbaar":
            bad_water_countries.append(c.name)
        if p.idp_needed:
            idp_countries.append(c.name)
        if p.driving == "links":
            left_driving_countries.append(c.name)
        if p.currency_code not in currencies:
            currencies.append(p.currency_code)

    has_warm, has_cold, has_rain = _route_climate_summary(stops, climate_override)
    if "wintersport" in styles_set:
        has_cold = True
    if "strand" in styles_set:
        has_warm = True

    def _reason(names: list[str]) -> str:
        if not names:
            return ""
        if len(names) <= 3:
            return " · ".join(names)
        return f"{', '.join(names[:2])} +{len(names) - 2}"

    # --- 1. SMART PACKING LIST ---
    qty = _qty_clothes(max(total_days, 1), handbagage)
    categories: list[dict[str, Any]] = []

    def item(
        item_id: str,
        label: str,
        *,
        note: str = "",
        reason: str = "",
        essential: bool = False,
    ) -> dict[str, Any]:
        return {
            "id": item_id,
            "label": label,
            "note": note,
            "reason": reason,
            "essential": essential,
        }

    # Category A: Documenten & Geld
    docs_items = [
        item(
            "doc-paspoort",
            "Paspoort" if non_eu_countries else "Paspoort of Nederlandse ID-kaart",
            note=(
                "Controleer geldigheid (min. 6 mnd na vertrek)"
                if flag_countries.get("passport_6m")
                else (
                    "Paspoort verplicht buiten de EU"
                    if non_eu_countries
                    else "Geldig tijdens hele reis"
                )
            ),
            reason=_reason(flag_countries.get("passport_6m", [])),
            essential=True,
        ),
        item(
            "doc-pinpas",
            "Pinpas (+ werelddekking aan)"
            if flag_countries.get("outside_eu_pin") or non_eu_countries
            else "Betaalpas / pinpas",
            note="Zet in je bank-app werelddekking aan"
            if non_eu_countries
            else "Contactloos betalen werkt vrijwel overal",
            essential=True,
        ),
        item(
            "doc-creditcard",
            "Creditcard (als back-up / voor borg)",
            note="Onmisbaar bij hotels, autohuur en buiten Europa",
            reason="Roadtrip"
            if "roadtrip" in styles_set
            else ("Buiten EU" if non_eu_countries else ""),
            essential=bool(non_eu_countries or "roadtrip" in styles_set),
        ),
        item(
            "doc-verzekering",
            "Zorgpas (EHIC) & polisnummer reisverzekering",
            note="Sla alarmnummer ook offline op in je telefoon",
            essential=True,
        ),
        item(
            "doc-kopie",
            "Digitale kopie paspoort & boekingen (offline)",
            note="In cloud + offline foto op telefoon",
        ),
    ]
    if visa_eta_countries or visa_evisa_countries or visa_voa_countries:
        v_all = visa_eta_countries + visa_evisa_countries + visa_voa_countries
        docs_items.append(
            item(
                "doc-visum",
                "Bevestiging ESTA / eTA / e-Visum (geprint + PDF)",
                note="Sommige grenscontroles vragen om een papieren uitdraai",
                reason=_reason(v_all),
                essential=True,
            )
        )
    if "roadtrip" in styles_set or idp_countries:
        docs_items.append(
            item(
                "doc-rijbewijs",
                "Nederlands rijbewijs"
                + (
                    " + Internationaal Rijbewijs (ANWB)"
                    if idp_countries and "roadtrip" in styles_set
                    else ""
                ),
                note="Verplicht bij autohuur / scooter buiten de EU"
                if idp_countries
                else "Verplicht als je gaat rijden",
                reason=_reason(idp_countries) if "roadtrip" in styles_set else "",
                essential="roadtrip" in styles_set,
            )
        )
    if flag_countries.get("yellow_fever_check") or flag_countries.get("malaria_risk"):
        docs_items.append(
            item(
                "doc-gele-boekje",
                "Vaccinatieboekje (Gele Boekje)",
                note="Belangrijk bij gele koorts-controle of GGD-overzicht",
                reason=_reason(
                    flag_countries.get("yellow_fever_check", [])
                    or flag_countries.get("malaria_risk", [])
                ),
                essential=bool(flag_countries.get("yellow_fever_check")),
            )
        )
    if flag_countries.get("cash_heavy"):
        docs_items.append(
            item(
                "doc-cash",
                "Klein beetje contant geld (noodreserve / eerste dag)",
                note="Handig voor streetfood, markten en aankomst",
                reason=_reason(flag_countries["cash_heavy"]),
            )
        )
    if flag_countries.get("driving_vignette") and "roadtrip" in styles_set:
        docs_items.append(
            item(
                "doc-vignet",
                "Tolvignet / milieusticker",
                note="Voorkomt hoge boetes in steden en op snelwegen",
                reason=_reason(flag_countries["driving_vignette"]),
                essential=True,
            )
        )
    if gezelschap == "gezin":
        docs_items.append(
            item(
                "doc-toestemming-kind",
                "Paspoort/ID kinderen (+ toestemmingsformulier indien 1 ouder)",
                note="Verplicht bij reizen met minderjarige zonder beide gezaghebbende ouders",
                reason="Met kinderen",
                essential=True,
            )
        )
    categories.append(
        {"id": "documenten", "title": "Documenten & Geld", "icon": "passport", "items": docs_items}
    )

    # Category B: Elektronica & Stroom
    elec_items = [
        item("elec-telefoon", "Telefoon + oplaadkabel", essential=True),
        item(
            "elec-powerbank",
            "Powerbank (altijd in handbagage!)",
            note="Mag nooit in ruimbagage vanwege lithiumbatterij",
            essential=True,
        ),
        item("elec-oortjes", "Koptelefoon of oordopjes (noise-cancelling fijn bij vliegen)"),
    ]
    if adapter_countries or partial_adapter_countries:
        plug_str = ", ".join(sorted(non_nl_plugs))
        if type_m_countries:
            elec_items.append(
                item(
                    "elec-adapter-m",
                    "Specifieke Type M reisstekker (Zuid-Afrika/Namibië)",
                    note="Standaard wereldstekkers passen vaak NIET op Type M!",
                    reason=_reason(type_m_countries),
                    essential=True,
                )
            )
        other_adapter = [
            n for n in (adapter_countries + partial_adapter_countries) if n not in type_m_countries
        ]
        if other_adapter:
            elec_items.append(
                item(
                    "elec-wereldstekker",
                    f"Wereldstekker / reisadapter (Type {plug_str})",
                    note="Nederlandse stekkers (Type C/F) passen hier niet zonder adapter"
                    if adapter_countries
                    else "Platte eurostekker past vaak wel, geaarde stekker heeft adapter nodig",
                    reason=_reason(other_adapter),
                    essential=bool(adapter_countries),
                )
            )
    if non_eu_countries:
        elec_items.append(
            item(
                "elec-esim",
                "Reis-eSIM geïnstalleerd op wifi vóór vertrek",
                note="Voorkomt € 5–€ 15/MB roamingkosten buiten de EU",
                reason=_reason([c.name for c in non_eu_countries]),
                essential=True,
            )
        )
    if "zaken" in styles_set:
        elec_items.append(
            item(
                "elec-laptop",
                "Laptop + compacte USB-C GaN oplader",
                reason="Zaken / werken",
                essential=True,
            )
        )
    if "roadtrip" in styles_set:
        elec_items.append(
            item(
                "elec-autolader",
                "USB-autolader + telefoonhouder voor navigatie",
                reason="Roadtrip",
                essential=True,
            )
        )
    if "wandelen" in styles_set or flag_countries.get("altitude"):
        elec_items.append(
            item("elec-hoofdlamp", "Compact hoofdlampje", reason="Natuur / zonsopkomst")
        )
    categories.append(
        {"id": "elektronica", "title": "Elektronica & Stroom", "icon": "plug", "items": elec_items}
    )

    # Category C: Kleding & Schoenen
    wash_note = (
        "Bij >10 dagen: tussendoor laten wassen scheelt de helft aan bagage"
        if total_days > 10
        else ""
    )
    clothes_items = [
        item("kl-ondergoed", f"{qty['underwear']}× ondergoed", note=wash_note, essential=True),
        item("kl-sokken", f"{qty['underwear']}× sokken", essential=True),
        item(
            "kl-shirts",
            f"{qty['shirts']}× T-shirts / tops",
            note="Kies sneldrogend/merino bij rondreizen" if "backpacken" in styles_set else "",
            essential=True,
        ),
        item("kl-broeken", f"{qty['bottoms']}× broek / korte broek", essential=True),
        item("kl-trui", f"{qty['sweaters']}× trui of vest (ook voor koude airco/vliegtuig)"),
        item("kl-slaap", "Slaapkleding / pyjama"),
        item("kl-schoenen", "Comfortabele ingelopen wandelschoenen / sneakers", essential=True),
    ]
    if has_warm or "strand" in styles_set:
        clothes_items.append(
            item(
                "kl-zwem",
                "Zwemkleding" + (" + slippers" if not handbagage else " + lichte slippers"),
                reason="Warm / strand",
            )
        )
        clothes_items.append(item("kl-zonnebril", "Zonnebril + pet of hoed", reason="Zon"))
    if has_rain or "wandelen" in styles_set:
        clothes_items.append(
            item("kl-regen", "Lichte waterdichte regenjas of poncho", reason="Regen / bergen")
        )
    if has_cold:
        clothes_items.append(
            item(
                "kl-warm",
                "Warme jas / donsjas + thermokleding (laagjes)",
                note="Voor koude avonden, bergen of winter",
                reason=_reason(
                    flag_countries.get("cold_nights", []) or flag_countries.get("altitude", [])
                )
                or ("Wintersport" if "wintersport" in styles_set else "Koud klimaat"),
                essential=True,
            )
        )
        clothes_items.append(item("kl-muts", "Muts, sjaal & handschoenen", reason="Kou / hoogte"))
    if flag_countries.get("temples"):
        clothes_items.append(
            item(
                "kl-tempel",
                "Luchtige broek/rok over de knie + sjaal (schouders bedekt)",
                note="Verplicht bij tempels, kerken en moskeeën",
                reason=_reason(flag_countries["temples"]),
            )
        )
    if "wintersport" in styles_set:
        clothes_items.extend(
            [
                item(
                    "kl-skijas",
                    "Ski-jas, skibroek & skisokken (3×)",
                    reason="Wintersport",
                    essential=True,
                ),
                item(
                    "kl-skibril",
                    "Skibril, helm & waterdichte handschoenen",
                    reason="Wintersport",
                    essential=True,
                ),
            ]
        )
    if "zaken" in styles_set:
        clothes_items.append(
            item(
                "kl-netjes",
                "Nette outfit / overhemd + bijpassende schoenen",
                reason="Zaken / werken",
            )
        )
    categories.append(
        {"id": "kleding", "title": "Kleding & Schoenen", "icon": "shirt", "items": clothes_items}
    )

    # Category D: Toiletartikelen & Gezondheid
    liquid_note = "Max. 100 ml per flacon in 1 doorzichtig 1-liter zipzakje!" if handbagage else ""
    health_items = [
        item("gez-tanden", "Tandenborstel + tandpasta", note=liquid_note, essential=True),
        item("gez-deo", "Deodorant & mini-douchegel / shampoo", note=liquid_note),
        item(
            "gez-zonnebrand",
            "Zonnebrand SPF 30–50"
            + (
                " (rifvriendelijk)"
                if has_warm and ("strand" in styles_set or flag_countries.get("tropical"))
                else ""
            ),
            note=liquid_note or "Beschermt ook bij bewolking en op hoogte",
            essential=bool(has_warm or "wintersport" in styles_set),
        ),
        item(
            "gez-medicijnen",
            "Persoonlijke medicijnen (+ Engelse verklaring indien nodig)",
            essential=True,
        ),
        item("gez-ehbo", "Compacte EHBO: pleisters, paracetamol, desinfecterende handgel"),
    ]
    if flag_countries.get("mosquito") or flag_countries.get("tropical"):
        health_items.append(
            item(
                "gez-deet",
                "Muggenspray (DEET 30–50% of Icaridine)",
                note="Beschermt tegen muggen, knutjes en dengue",
                reason=_reason(
                    flag_countries.get("mosquito", []) or flag_countries.get("tropical", [])
                ),
                essential=True,
            )
        )
    if flag_countries.get("malaria_risk"):
        health_items.append(
            item(
                "gez-malaria",
                "Malariatabletten (indien geadviseerd door GGD)",
                reason=_reason(flag_countries["malaria_risk"]),
            )
        )
    if bad_water_countries:
        health_items.append(
            item(
                "gez-ors",
                "ORS (rehydratiezout) & diarreeremmer (loperamide)",
                note="Kleine moeite, groot verschil bij reizigersdiarree",
                reason=_reason(bad_water_countries),
            )
        )
    if "wandelen" in styles_set:
        health_items.append(
            item("gez-blaren", "Blarenpleisters (Compeed) & tekentang", reason="Natuur & wandelen")
        )
    if has_cold or "wintersport" in styles_set or flag_countries.get("altitude"):
        health_items.append(item("gez-lip", "Lippenbalsem met SPF", reason="Kou / hoogte"))
    if handbagage:
        health_items.append(
            item(
                "gez-zipzak",
                "Doorzichtig 1-liter zipzakje voor alle vloeistoffen (≤ 100 ml)",
                note="Geen zakmes, schaartje >6 cm of grote flessen meenemen!",
                reason="Alleen handbagage",
                essential=True,
            )
        )
    categories.append(
        {
            "id": "gezondheid",
            "title": "Toiletartikelen & Gezondheid",
            "icon": "heart",
            "items": health_items,
        }
    )

    # Category E: Onderweg & Specifiek voor jouw stijl
    gear_items = [
        item("bag-dagtas", "Lichte dagrugzak (15–25L)", essential=True),
        item(
            "bag-fles",
            "Hervulbare drinkfles (leeg door security)",
            note="Met filterfles extra handig bij niet-drinkbaar kraanwater"
            if bad_water_countries
            else "",
        ),
        item(
            "bag-oordoppen",
            "Oordopjes & slaapmasker",
            note="Goud waard in vliegtuig, trein of lichte zomernachten",
        ),
        item("bag-cubes", "Packing cubes + waszakje voor vuile was"),
    ]
    if "backpacken" in styles_set:
        gear_items.extend(
            [
                item(
                    "bag-slot",
                    "TSA-cijferslotje (voor hostelkluisjes & rugzak)",
                    reason="Backpacken",
                ),
                item("bag-handdoek", "Sneldrogende microvezel handdoek", reason="Backpacken"),
                item(
                    "bag-raincover", "Regenhoes / flightbag voor je backpack", reason="Backpacken"
                ),
            ]
        )
    if "strand" in styles_set:
        gear_items.extend(
            [
                item(
                    "bag-strandlaken",
                    "Lichtgewicht strandlaken (hamamdoek/microvezel)",
                    reason="Strand & zon",
                ),
                item("bag-drybag", "Waterdichte drybag / telefoonhoesje", reason="Strand & zon"),
            ]
        )
    if "wandelen" in styles_set or flag_countries.get("malaria_risk"):
        gear_items.append(
            item(
                "bag-verrekijker", "Compacte verrekijker (voor wildlife & bergen)", reason="Natuur"
            )
        )
    if gezelschap == "gezin":
        gear_items.extend(
            [
                item(
                    "bag-vermaak",
                    "Vermaak voor onderweg (downloads op tablet, spelletje, snacks)",
                    reason="Met kinderen",
                ),
                item(
                    "bag-kinder-ehbo",
                    "Kinder-paracetamol, thermometer & extra setje kleding in handbagage",
                    reason="Met kinderen",
                ),
            ]
        )
    categories.append(
        {
            "id": "onderweg",
            "title": "Onderweg & Slimme Extras",
            "icon": "backpack",
            "items": gear_items,
        }
    )

    # --- 2. ROUTE-OVERKOEPELENDE INZICHTEN ---
    insights: list[dict[str, str]] = []
    if eu_countries and non_eu_countries:
        insights.append(
            {
                "tone": "warn",
                "title": "Let op: je steekt de EU-roaminggrens over",
                "body": (
                    f"In {', '.join(c.name for c in eu_countries)} gebruik je gewoon je Nederlandse bundel, "
                    f"maar in {', '.join(c.name for c in non_eu_countries)} betaal je hoge roamingkosten. "
                    "Zet dataroaming uit vóór de grens en schakel een eSIM in."
                ),
            }
        )
    elif non_eu_countries:
        insights.append(
            {
                "tone": "info",
                "title": f"Buiten EU-roaming ({len(non_eu_countries)} {'land' if len(non_eu_countries) == 1 else 'landen'})",
                "body": "Je Nederlandse mobiele bundel geldt hier niet. Bekijk hieronder direct het goedkoopste eSIM-advies voor jouw route.",
            }
        )
    elif eu_countries:
        insights.append(
            {
                "tone": "good",
                "title": "Volledig binnen EU-roaming",
                "body": "Op je hele route gebruik je gewoon je Nederlandse databundel zonder extra eSIM-kosten.",
            }
        )

    if type_m_countries:
        insights.append(
            {
                "tone": "warn",
                "title": f"Speciale Type M-stekker nodig ({', '.join(type_m_countries)})",
                "body": "Veel universele wereldstekkers passen niet op de grote 3-pins Type M stopcontacten. Neem een losse Zuid-Afrika-adapter mee.",
            }
        )
    elif adapter_countries:
        insights.append(
            {
                "tone": "warn",
                "title": f"Wereldstekker nodig (Type {', '.join(sorted(non_nl_plugs))})",
                "body": f"In {', '.join(adapter_countries)} passen Nederlandse stekkers niet direct in het stopcontact.",
            }
        )
    elif stops:
        insights.append(
            {
                "tone": "good",
                "title": "Geen reisstekker nodig",
                "body": (
                    "Op je hele route passen Nederlandse stekkers"
                    + (
                        f" (in {', '.join(partial_adapter_countries)} passen platte eurostekkers altijd; voor dikke geaarde stekkers is een adapter soms handig)."
                        if partial_adapter_countries
                        else "."
                    )
                ),
            }
        )

    if visa_eta_countries or visa_evisa_countries:
        parts = []
        if visa_eta_countries:
            parts.append(f"ETA/ESTA vooraf: {', '.join(visa_eta_countries)}")
        if visa_evisa_countries:
            parts.append(f"e-Visum vooraf: {', '.join(visa_evisa_countries)}")
        insights.append(
            {
                "tone": "warn",
                "title": "Verplichte reistoestemming vóór vertrek",
                "body": " · ".join(parts) + ". Regel dit op tijd via de officiële overheidssites.",
            }
        )

    if month and stops:
        off_season = [c.name for c, _, p in stops if p.best_months and month not in p.best_months]
        in_season = [c.name for c, _, p in stops if p.best_months and month in p.best_months]
        m_name = MONTH_NAMES_NL.get(month, "")
        if off_season and in_season:
            insights.append(
                {
                    "tone": "info",
                    "title": f"Seizoenscheck voor {m_name}",
                    "body": f"Topmaand voor {', '.join(in_season)}. Voor {', '.join(off_season)} valt {m_name} buiten de klassieke piekmaanden — check neerslag of temperatuur extra goed.",
                }
            )
        elif off_season:
            insights.append(
                {
                    "tone": "info",
                    "title": f"Reistijd-tip voor {m_name}",
                    "body": f"{m_name.capitalize()} valt buiten de meest ideale maanden voor {', '.join(off_season)} (vaak rustiger en goedkoper, maar neem extra regenkleding of laagjes mee).",
                }
            )
        elif in_season:
            insights.append(
                {
                    "tone": "good",
                    "title": f"Sterke reismaand: {m_name}",
                    "body": f"{m_name.capitalize()} ligt in de aanbevolen reistijd voor je hele route.",
                }
            )

    if len(left_driving_countries) > 0 and "roadtrip" in styles_set:
        insights.append(
            {
                "tone": "info",
                "title": f"Links rijden in {', '.join(left_driving_countries)}",
                "body": "Kies bij een huurauto voor een automaat — dat schakelt een stuk rustiger als je links rijdt.",
            }
        )

    # --- 3. VERTREKCHECKLIST (TIJDLIJN) ---
    timeline: list[dict[str, Any]] = []
    six_weeks: list[str] = []
    if flag_countries.get("passport_6m") or non_eu_countries:
        six_weeks.append(
            "Controleer of je paspoort nog minstens 6 maanden geldig is en genoeg lege pagina's heeft."
        )
    else:
        six_weeks.append("Controleer de geldigheid van je paspoort of Nederlandse ID-kaart.")
    if visa_evisa_countries:
        six_weeks.append(
            f"Vraag je e-visum aan voor {', '.join(visa_evisa_countries)} (reken op 1–2 weken verwerking)."
        )
    if visa_eta_countries:
        six_weeks.append(
            f"Vraag je elektronische reistoestemming (ESTA/eTA/NZeTA) aan voor {', '.join(visa_eta_countries)}."
        )
    if (
        flag_countries.get("mosquito")
        or flag_countries.get("malaria_risk")
        or flag_countries.get("yellow_fever_check")
    ):
        six_weeks.append(
            "Plan een GGD-reisadvies/vaccinatiecheck (o.a. DTP, Hepatitis A, eventueel malaria of gele koorts)."
        )
    if idp_countries and "roadtrip" in styles_set:
        six_weeks.append(
            f"Haal een Internationaal Rijbewijs bij een ANWB-winkel voor {', '.join(idp_countries)}."
        )
    if non_eu_countries:
        six_weeks.append(
            "Check of je reisverzekering werelddekking (en eventueel bergsport/duiken) omvat."
        )
    timeline.append({"phase": "4–6 weken voor vertrek", "tasks": six_weeks})

    one_week: list[str] = []
    if non_eu_countries or flag_countries.get("outside_eu_pin"):
        one_week.append(
            "Zet in je bank-app werelddekking (buiten Europa) aan op je pinpas en check je creditcardlimiet."
        )
    if adapter_countries or type_m_countries:
        one_week.append("Bestel de juiste reisstekker zodat je niet op Schiphol te veel betaalt.")
    one_week.append(
        "Download offline Google Maps-kaarten van alle regio's op je route en maak digitale paspoortkopieën."
    )
    if flag_countries.get("driving_vignette") and "roadtrip" in styles_set:
        one_week.append("Regel tolvignetten of milieustickers online vóór vertrek.")
    timeline.append({"phase": "1–2 weken voor vertrek", "tasks": one_week})

    day_before: list[str] = []
    if non_eu_countries:
        day_before.append(
            "Installeer je reis-eSIM thuis op wifi (activeer pas op de bestemming) en zet NL-dataroaming uit."
        )
    day_before.append(
        "Check online in (24–30 uur vooraf), download boardingpasses en leg je powerbank in je handbagage."
    )
    if visa_voa_countries or visa_eta_countries or visa_evisa_countries:
        day_before.append("Print belangrijke visum-/ETA-bevestigingen en je eerste hoteladres uit.")
    day_before.append(
        "Laad telefoon, powerbank en koptelefoon volledig op en zet thuis de verwarming laag."
    )
    timeline.append({"phase": "1–2 dagen voor vertrek", "tasks": day_before})

    # --- 4. COUNTRY CARDS ---
    country_cards: list[dict[str, Any]] = []
    for idx, (c, days, p) in enumerate(stops, start=1):
        month_ok = None
        if month and p.best_months:
            month_ok = month in p.best_months
        country_cards.append(
            {
                "order": idx,
                "code": c.code,
                "name": c.name,
                "slug": c.slug,
                "flag": c.flag,
                "region_name": c.region_name,
                "days": days,
                "eu_roaming": c.eu_roaming,
                "has_map": c.has_map,
                "plugs_label": p.plugs_label,
                "voltage": p.voltage,
                "adapter_needed": p.adapter_needed,
                "partial_adapter": p.partial_adapter,
                "currency_code": p.currency_code,
                "currency_name": p.currency_name,
                "cash_tip": p.cash_tip,
                "visa": p.visa,
                "visa_action": p.visa_action,
                "water": p.water,
                "water_note": p.water_note,
                "driving": p.driving,
                "idp_needed": p.idp_needed,
                "climate": p.climate,
                "best_months": list(p.best_months),
                "best_months_label": p.best_months_label,
                "month_ok": month_ok,
                "tips": list(p.tips),
                "curated": p.curated,
                "esim_url": f"https://esimreisvergelijker.nl/esim/{c.slug}",
                "page_url": f"/paklijst/{c.slug}",
            }
        )

    total_items = sum(len(cat["items"]) for cat in categories)
    return {
        "summary": {
            "country_count": len(stops),
            "total_days": total_days,
            "total_items": total_items,
            "eu_count": len(eu_countries),
            "non_eu_count": len(non_eu_countries),
            "adapter_needed": bool(adapter_countries),
            "plugs_needed": sorted(non_nl_plugs),
            "currencies": currencies,
            "handbagage": handbagage,
            "gezelschap": gezelschap,
            "month": month,
            "month_name": MONTH_NAMES_NL.get(month) if month else None,
            "month_short": MONTH_SHORT_NL.get(month) if month else None,
            "styles": sorted(styles_set),
        },
        "insights": insights,
        "categories": categories,
        "countries": country_cards,
        "timeline": timeline,
    }
