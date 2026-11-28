"""Structured data (JSON-LD) and country/route/style FAQs for rich Dutch SEO."""

from __future__ import annotations

import json
from typing import Any

from reispaklijst.countries import Country
from reispaklijst.packing import CuratedRoute, PackingStyle
from reispaklijst.travel_data import CountryProfile


def jsonld_script(data: dict[str, Any] | list[dict[str, Any]]) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def website_schema(site_url: str) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "Reispaklijst.nl",
        "url": site_url,
        "inLanguage": "nl-NL",
        "description": "Voer je reis in langs één of meerdere landen en krijg direct je persoonlijke paklijst, praktische tips per land en eSIM-advies.",
    }


def webapp_schema(site_url: str) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Reispaklijst.nl — Reisroute & Slimme Paklijst",
        "url": site_url,
        "applicationCategory": "TravelApplication",
        "operatingSystem": "Web",
        "inLanguage": "nl-NL",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "EUR"},
    }


def breadcrumb_schema(site_url: str, crumbs: list[tuple[str, str]]) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": idx,
                "name": name,
                "item": f"{site_url}{path}" if path.startswith("/") else path,
            }
            for idx, (name, path) in enumerate(crumbs, start=1)
        ],
    }


def faq_schema(faqs: list[tuple[str, str]]) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
            for q, a in faqs
        ],
    }


def country_faqs(country: Country, profile: CountryProfile) -> list[tuple[str, str]]:
    if profile.adapter_needed:
        plug_ans = (
            f"Ja, voor {country.name} heb je een reisstekker nodig. "
            f"Daar worden {profile.plugs_label} stopcontacten gebruikt ({profile.voltage}), "
            "waar Nederlandse stekkers (Type C/F) niet zonder adapter in passen."
        )
    elif profile.partial_adapter:
        plug_ans = (
            f"Meestal niet voor platte eurostekkers (Type C), maar {country.name} gebruikt "
            f"{profile.plugs_label} ({profile.voltage}). Voor dikke geaarde Nederlandse stekkers is een adapter soms handig."
        )
    else:
        plug_ans = (
            f"Nee, voor {country.name} heb je geen wereldstekker nodig. "
            f"De stopcontacten ({profile.plugs_label}, {profile.voltage}) zijn geschikt voor Nederlandse stekkers."
        )

    if country.eu_roaming:
        esim_ans = (
            f"Nee, {country.name} valt binnen de EU-roamingzone. Met een Nederlands mobiel abonnement "
            "gebruik je hier gewoon je eigen databundel zonder extra kosten (let alleen bij lange reizen op de fair-use limiet)."
        )
    else:
        esim_ans = (
            f"Ja, {country.name} valt buiten de EU-roamingzone. Roamen met je Nederlandse simkaart kan erg duur zijn; "
            f"met een reis-eSIM (vergelijkbaar via esimreisvergelijker.nl) ben je meestal vanaf enkele euro's direct online bij aankomst."
        )

    water_ans = {
        "drinkbaar": f"Ja, in {country.name} is het kraanwater over het algemeen veilig om te drinken. {profile.water_note}",
        "voorzichtig": f"Dat verschilt per plek in {country.name}. {profile.water_note}",
        "niet_drinkbaar": f"Nee, het wordt afgeraden om in {country.name} kraanwater te drinken. {profile.water_note}",
    }.get(profile.water, profile.water_note)

    return [
        (f"Heb ik een wereldstekker nodig voor {country.name}?", plug_ans),
        (f"Heb ik een visum nodig voor {country.name} als Nederlander?", profile.visa),
        (f"Kan ik in {country.name} water uit de kraan drinken?", water_ans),
        (f"Heb ik een eSIM nodig voor {country.name}?", esim_ans),
        (
            f"Wat is de beste reistijd voor {country.name}?",
            f"De beste maanden om {country.name} te bezoeken zijn over het algemeen: {profile.best_months_label}. "
            f"Het klimaat is overwegend {profile.climate}.",
        ),
    ]


def style_faqs(style: PackingStyle) -> list[tuple[str, str]]:
    return [
        (
            f"Hoe pas ik deze paklijst voor {style.name.lower()} aan op mijn bestemming?",
            "Kies bovenaan één of meerdere landen op de kaart (of via de zoekbalk) en stel je aantal dagen in. "
            "De paklijst voegt automatisch landspecifieke items toe zoals de juiste stekker, muggenspray of visumchecks.",
        ),
        (
            "Wordt mijn afgevinkte paklijst bewaard?",
            "Ja, alles wat je afvinkt en toevoegt wordt automatisch opgeslagen in je eigen browser (zonder account). "
            "Je kunt je reis ook via een directe link delen of als printvriendelijke checklist afdrukken.",
        ),
        (
            "Hoeveel kleding moet ik meenemen bij een langere reis?",
            "Voor reizen langer dan 10 dagen is het slimmer om voor 7 tot 10 dagen kleding in te pakken en onderweg één keer te wassen. "
            "Onze slimme paklijst houdt hier automatisch rekening mee.",
        ),
    ]


def route_faqs(route: CuratedRoute, country_names: list[str]) -> list[tuple[str, str]]:
    joined = ", ".join(country_names)
    return [
        (
            f"Kan ik de route door {joined} aanpassen?",
            "Ja! Klik op 'Open in routebouwer' om direct landen toe te voegen, te verwijderen, de volgorde te wijzigen of het aantal dagen per land aan te passen.",
        ),
        (
            f"Hoe regel ik mobiel internet op een rondreis door {joined}?",
            "In het tabblad eSIM-advies zie je direct voor welke landen je een eSIM nodig hebt, hoeveel GB we aanraden én of één regionale bundel voordeliger is dan losse eSIMs per land.",
        ),
        (
            "Wat neem ik mee als ik door meerdere landen met verschillend klimaat reis?",
            "Pak in ademende laagjes (T-shirt, fleece/trui, lichte wind- en waterdichte jas). Onze paklijst combineert automatisch alle landen op je route zodat je geen dubbele spullen meeneemt.",
        ),
    ]
