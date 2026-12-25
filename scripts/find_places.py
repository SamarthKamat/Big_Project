"""One-off: look up where each location in the restaurant file is, for the website's map.

    python scripts/find_places.py

Uses OpenStreetMap's free place search, politely (one question per second), and remembers the
answers in data/places.json so nobody has to ask twice. Data © OpenStreetMap contributors (ODbL).
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

import httpx

DATA = Path(__file__).resolve().parent.parent / "data"
PLACES = DATA / "places.json"

# Nicknames and landmarks the place search does not know, written the way a map would.
KNOWN_AS = {
    "Abbot Kinney": "Abbot Kinney Boulevard, Venice, Los Angeles",
    "Arts District": "Arts District, Los Angeles",
    "Beverly Grove": "Beverly Grove, Los Angeles",
    "Chinatown": "Chinatown, Los Angeles",
    "Downtown LA": "Downtown Los Angeles",
    "DTLA": "Downtown Los Angeles",
    "East LA": "East Los Angeles",
    "historic center of Chinatown": "Chinatown, Los Angeles",
    "Lake Tahoe (South Shore)": "South Lake Tahoe",
    "Larchmont Village": "Larchmont Boulevard, Los Angeles",
    "Little India (Artesia)": "Artesia",
    "Little Tokyo": "Little Tokyo, Los Angeles",
    "Mid-Wilshire": "Mid-Wilshire, Los Angeles",
    "Napa Valley": "Napa",
    "North Brand Boulevard in Glendale": "North Brand Boulevard, Glendale",
    "Old Town San Diego": "Old Town, San Diego",
    "Picfair Village": "Mid-City, Los Angeles",
    "Sawtelle Japantown": "Sawtelle, Los Angeles",
    "Tehrangeles": "Westwood, Los Angeles",
    "Tehrangeles (Westwood)": "Westwood, Los Angeles",
    "Topanga Canyon": "Topanga",
    "Truckee (Lake Tahoe)": "Truckee",
    "Westwood": "Westwood, Los Angeles",
    "Yosemite (Mariposa)": "Mariposa",
}


def as_question(location: str) -> str:
    """"Temescal (Oakland)" becomes "Temescal, Oakland, California"."""
    if location in KNOWN_AS:
        return KNOWN_AS[location] + ", California"
    text = re.sub(r"\s*\(([^)]+)\)", r", \1", location)
    text = re.sub(r"\bDTLA\b", "Los Angeles", text)
    return re.sub(r"^The\s+", "", text) + ", California"


def main() -> None:
    restaurants = json.loads((DATA / "structured_restaurant_data.json").read_text("utf-8"))
    places = json.loads(PLACES.read_text("utf-8")) if PLACES.exists() else {}
    wanted = sorted({r["location"] for r in restaurants} - set(places))
    print(f"{len(wanted)} places to look up")
    with httpx.Client(headers={"User-Agent": "connoisseur-companion-build/1.0"}, timeout=30) as web:
        for location in wanted:
            answer = web.get("https://nominatim.openstreetmap.org/search", params={
                "q": as_question(location), "format": "jsonv2", "limit": 1,
                "viewbox": "-124.6,42.1,-114,32.4", "bounded": 1,
            })
            answer.raise_for_status()
            found = answer.json()
            if found:
                places[location] = {"lat": round(float(found[0]["lat"]), 4), "lng": round(float(found[0]["lon"]), 4),
                                    "found": found[0]["display_name"]}
                print(f"  {location:<34} {found[0]['display_name'][:90]}")
            else:
                print(f"  {location:<34} NOT FOUND, add it to KNOWN_AS")
            PLACES.write_text(json.dumps(places, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8")
            time.sleep(1.1)


if __name__ == "__main__":
    main()
