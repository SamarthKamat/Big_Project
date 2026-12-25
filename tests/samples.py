"""Small made-up examples used only by the tests."""

import json
import shutil
import tempfile
from pathlib import Path

PARAGRAPH = (
    "Tucked behind a surf shop in Encinitas, The Copper Ladle is a cozy soup bar doing slow-simmered "
    "California comfort food. It holds a 4.6-star rating and a modest $$ price tag. Regulars line up "
    "for the roasted poblano chowder and the sourdough bread bowl. The mood is mellow and neighborly, "
    "with mismatched chairs and a tiny herb garden out back. Be warned: parking is a headache."
)

CARD = {
    "name": "The Copper Ladle",
    "location": "Encinitas",
    "type": "cozy soup bar",
    "food_style": "California comfort food",
    "rating": 4.6,
    "price_range": 2,
    "signatures": ["roasted poblano chowder", "sourdough bread bowl"],
    "vibe": "mellow and neighborly",
    "environment": "mismatched chairs and a tiny herb garden out back",
    "shortcomings": ["parking is a headache"],
}


def record(item_id, name, location="Napa", **changes):
    return {**CARD, "name": name, "location": location, **changes, "itemId": item_id}


THREE_RESTAURANTS = [
    record(1000001, "Maison Verdier", "Napa", price_range=4, rating=4.9),
    record(1000002, "Mar de Cortez", "Santa Monica", price_range=1, rating=4.2),
    record(1000003, "Noodle Harbor", "Oakland", rating=None),
]


class TemporaryDatabaseFile:
    """A throw-away data file in its own folder, so tests never touch the real one."""

    def __init__(self, records=THREE_RESTAURANTS):
        self.folder = Path(tempfile.mkdtemp())
        self.path = self.folder / "restaurants.json"
        self.path.write_text(json.dumps(records), encoding="utf-8")

    def read(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def remove(self):
        shutil.rmtree(self.folder)
