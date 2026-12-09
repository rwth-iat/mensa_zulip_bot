#!/usr/bin/env python3

# Copyright 2020 by Michael Thies <mail@mhthies.de>
# Copyright 2026 by Chair of Information and Automation Systems for Process and Material Technology (IAT),
# RWTH Aachen University
#
# Permission is hereby granted, free of charge, to any person obtaining
# a copy of this software and associated documentation files (the
# "Software"), to deal in the Software without restriction, including
# without limitation the rights to use, copy, modify, merge, publish,
# distribute, sublicense, and/or sell copies of the Software, and to
# permit persons to whom the Software is furnished to do so, subject to
# the following conditions:
#
# The above copyright notice and this permission notice shall be
# included in all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
# EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
# MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
# NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
# LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
# OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
# WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""
Zulip bot for sending Mensa Academica Aachen's menu to the PLT Zulip chat every workday at 11:25.
"""
import configparser
import datetime
import logging
from typing import Iterable, Optional

import time
import os.path
import re

import pytz
import zulip
import mensa

__author__ = "Michael Thies <mail@mhthies.de>"
__version__ = "1.0"

# Jump to the menu on the page, not the top
MENU_ANCHOR = "#msp-speiseplan-auswahl"

INFO_TIME = datetime.time(11, 25, 00, tzinfo=pytz.timezone('Europe/Berlin'))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main_loop():
    logger.info("Initializing client ...")
    config_file = os.path.join(os.path.dirname(__file__), "config.ini")
    config = configparser.ConfigParser()
    config.read(config_file)
    zulip_client = zulip.Client(config_file=config_file)
    stream_name = config['message']['stream']
    logger.info("Starting into main loop ...")
    while True:
        try:
            # Calculate time until message and sleep
            sleep_time = calculate_sleep_time()
            logger.info("Scheduling next message for {}.".format(sleep_time))
            logarithmic_sleep(sleep_time)

            # Send messages
            send_menu(zulip_client, stream_name)

            # Prevent fast retriggering
            time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Received KeyboardInterrupt. Exiting …")
            return
        except Exception as e:
            logger.error("Exception in main loop:", exc_info=e)


def calculate_sleep_time() -> datetime.datetime:
    now = datetime.datetime.now(tz=INFO_TIME.tzinfo)
    res = now.replace(hour=INFO_TIME.hour, minute=INFO_TIME.minute, second=INFO_TIME.second,
                      microsecond=INFO_TIME.microsecond)
    if res <= now:
        res += datetime.timedelta(days=1)

    # Skip the weekend
    if res.weekday() >= 5:
        res += datetime.timedelta(days=7 - res.weekday())

    return res


def logarithmic_sleep(target: datetime.datetime):
    while True:
        diff = (target - datetime.datetime.now(tz=datetime.timezone.utc)).total_seconds()
        if diff < 0.2:
            time.sleep(diff)
            return
        else:
            time.sleep(diff/2)


def send_menu(client: zulip.Client, stream: str):
    logger.info("Fetching menu data ...")
    today = datetime.date.today()
    canteen = mensa.Canteens.MENSA_ACADEMICA
    try:
        dishes = mensa.fetch_menu(canteen, today)
    except Exception as e:
        logger.error("Error while fetching canteen menu:", exc_info=e)
        return
    logger.info("Fetching menu data finished.")
    if not dishes:
        logger.info("No dishes on today's menu. Not sending anything.")
        return

    formatted_menu = (
        "# Speiseplan [Mensa Academica]({}) {:%d.%m.%Y}\n\n"
        "| | Gericht | Fleisch | Preis |\n|---|---|---|---:|\n".format(
            mensa.menu_url(canteen, today) + MENU_ANCHOR, today)
        + "\n".join(
            "| **{}** | {} | {} | {} |".format(
                dish.category, format_title(dish.title), meat_emojis(dish.meat), format_price(dish.price_student))
            for dish in dishes)
    )

    subject = "Mensa Speiseplan {:%d.%m.%Y}".format(datetime.date.today())
    logger.info("Sending messages ...")
    client.send_message({
        "type": "stream",
        "to": [stream],
        "subject": subject,
        "content": formatted_menu,
    })

    client.send_message({
        "type": "stream",
        "to": [stream],
        "subject": subject,
        "content": "@all Wer kommt mit essen? Bitte mit 👍 oder 👎 reagieren.",
    })
    logger.info("Sending messages finished.")


MEAT_ICONS = {
    mensa.MeatType.RIND: "🐂",
    mensa.MeatType.SCHWEIN: "🐖",
    mensa.MeatType.GEFLUEGEL: "🐔",
    mensa.MeatType.VEGETARIAN: "🧀",
    mensa.MeatType.VEGAN: "🥦",
    mensa.MeatType.FISCH: "🐟",
}


def format_price(price: Optional[str]) -> str:
    """Keep number and currency sign together; a normal space lets narrow table columns wrap before the euro sign."""
    return re.sub(r"\s+", "\u00a0", price) if price else ""


def format_title(title: str) -> str:
    """Main component first, side components (separated by ' | ' on the website) in angle brackets."""
    main_component, *aux_components = title.split(" | ")
    return main_component + (" 〈{}〉".format(" • ".join(aux_components)) if aux_components else "")


def meat_emojis(meat: Iterable[mensa.MeatType]) -> str:
    meat = set(meat)
    if mensa.MeatType.VEGAN in meat:
        meat.discard(mensa.MeatType.VEGETARIAN)
    return " ".join(MEAT_ICONS[m] for m in meat)


if __name__ == "__main__":
    main_loop()
