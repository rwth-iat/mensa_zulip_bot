# Copyright 2026 by Chair of Information and Automation Systems for Process and Material Technology (IAT),
# RWTH Aachen University
#
# Published under the MIT license, see LICENSE.
#
# This module replaces the archived `mensa_aachen` package by Michael Thies <mail@mhthies.de> (MIT license,
# Copyright 2020), https://github.com/mhthies/mensa_aachen, and follows its interface ideas (canteen and meat type
# enums, dish model). The scraping code is new, as the website has changed.
"""
Fetch and parse the daily menu of a canteen of Studierendenwerk Aachen.

This replaces the archived `mensa_aachen` package, whose scraper targeted the old website. The current site
(https://www.studierendenwerk-aachen.de/essen/) renders the menu server-side; a canteen and a day are selected via the
`msp_mensa` and `msp_day` query parameters.
"""
import datetime
import enum
import re
import urllib.parse
import urllib.request
from typing import List, NamedTuple, Optional

from bs4 import BeautifulSoup  # type: ignore
import bs4  # type: ignore

BASE_URL = "https://www.studierendenwerk-aachen.de/essen/"
USER_AGENT = "mensa_zulip_bot (+https://github.com/rwth-iat/mensa_zulip_bot)"


class Canteens(enum.Enum):
    """Canteen IDs of the (German) website. Note that the English website uses different IDs."""
    BISTRO_TEMPLERGRABEN = 6138
    MENSA_ACADEMICA = 3366
    MENSA_AHORNSTRASSE = 3363
    MENSA_BAYERNALLEE = 3365
    MENSA_EUPENER_STRASSE = 3362
    MENSA_JUELICH = 3364
    MENSA_KMAC = 3359
    MENSA_SUEDPARK = 3360
    MENSA_VITA = 3361


class MeatType(enum.Enum):
    RIND = "rind"
    SCHWEIN = "schwein"
    GEFLUEGEL = "gefluegel"
    FISCH = "fisch"
    VEGETARIAN = "olv"
    VEGAN = "vegan"


class Dish(NamedTuple):
    counter: str
    """Name of the counter ('Theke'), e.g. 'Standardgerichte' or 'Wok'"""
    category: str
    """Category label of the dish itself, e.g. 'Tellergericht mit Fleisch'"""
    title: str
    """Name of the dish, with allergen/additive codes removed and components joined by ' | '"""
    meat: List[MeatType]
    price_student: Optional[str]


def fetch_menu(canteen: Canteens, date: datetime.date) -> List[Dish]:
    """Fetch the menu of the given canteen and day. Returns an empty list if there is no menu for that day."""
    html = fetch_html(canteen, date)
    if displayed_date(html) != date:
        # For days without a menu (holidays, weekends, far future), the website does not return an empty plan but
        # silently shows another day. Don't mistake that for the requested day's menu.
        return []
    return parse_menu(html)


def displayed_date(html: str) -> Optional[datetime.date]:
    """The day the page actually shows, taken from the highlighted day tab (None if there is none)."""
    soup = BeautifulSoup(html, "html.parser")
    link = soup.select_one("li.msp-tab--active a[href]")
    if link is None:
        return None
    match = re.search(r"msp_day=(\d{4}-\d{2}-\d{2})", link["href"])
    return datetime.date.fromisoformat(match.group(1)) if match else None


def menu_url(canteen: Canteens, date: datetime.date) -> str:
    query = urllib.parse.urlencode({"msp_mensa": canteen.value, "msp_day": date.isoformat()})
    return "{}?{}".format(BASE_URL, query)


def fetch_html(canteen: Canteens, date: datetime.date) -> str:
    request = urllib.request.Request(menu_url(canteen, date), headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def parse_menu(html: str) -> List[Dish]:
    soup = BeautifulSoup(html, "html.parser")
    plan = soup.find("section", class_="msp-speiseplan")
    if plan is None:
        raise ValueError("Menu section not found. Has the website layout changed again?")

    dishes = []
    for counter in plan.find_all("div", class_="msp-kategorie"):
        counter_name = counter.get("data-cat-label", "")
        for item in counter.find_all("li", class_="msp-gericht"):
            dishes.append(parse_dish(item, counter_name))
    return dishes


def parse_dish(item: bs4.Tag, counter_name: str) -> Dish:
    name = item.find(class_="msp-gericht-name")
    if name is None:
        raise ValueError("Dish without name found. Has the website layout changed again?")

    category_tag = name.find(class_="msp-gericht-kategorie")
    category = category_tag.get_text(strip=True).rstrip(":") if category_tag else ""
    if category_tag:
        category_tag.extract()
    for code in name.find_all("sup", class_="msp-code"):
        code.extract()
    title = re.sub(r"\s+", " ", name.get_text(" ", strip=True))
    title = re.sub(r"\s+([,.;])", r"\1", title)

    classes = item.get("class", [])
    meat = [m for m in MeatType if "msp-diet-" + m.value in classes]

    price = item.find(class_="msp-preis-student")
    return Dish(counter_name, category, title, meat, price.get_text(strip=True) if price else None)
