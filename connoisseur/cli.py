"""The front desk: a command-line app for looking after the restaurant file.

Run it with:   python -m connoisseur.cli

Reading is free. Anything that changes the file (add, edit, delete, undo) stops at a security
check and only goes ahead if you type "yes".
"""

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path
from typing import Callable, List, Optional

from pydantic import ValidationError

from .entry import NewEntry, StructuringError, new_data_entry_process
from .evidence import SAYS_NOTHING
from .schema import FIELD_LABELS, LIST_FIELDS, OPTIONAL_FIELDS, explain_problems
from .store import DatabaseError, RestaurantDatabase

DEFAULT_FILE = Path(__file__).resolve().parent.parent / "data" / "structured_restaurant_data.json"
LINE = "=" * 64
PAGE_SIZE = 20


def dollars(price: Optional[int]) -> str:
    return "$" * price if price else "-"


def parse_value(field: str, typed: str):
    """Turn what a person typed into the right kind of value for that box."""
    typed = typed.strip()
    cleared = typed.lower() == "none"
    if field in LIST_FIELDS:
        return [] if cleared else [part.strip() for part in typed.split(";") if part.strip()]
    if field in OPTIONAL_FIELDS and cleared:
        return None
    if field == "price_range" and typed and set(typed) == {"$"}:
        return len(typed)
    return typed


class RestaurantManager:
    """The menu and everything behind it.

    `ask` and `say` default to the normal input() and print(). The tests and the website's
    practice terminal pass in their own versions, so all of them run this same code.
    """

    def __init__(
        self,
        database: RestaurantDatabase,
        structure: Callable[[str], NewEntry] = new_data_entry_process,
        ask: Optional[Callable[[str], str]] = None,
        say: Optional[Callable[[str], None]] = None,
    ):
        self.db = database
        self.structure = structure
        self.ask = ask or (lambda prompt: input(prompt))
        self.say = say or (lambda text="": print(text))

    # -- the menu -----------------------------------------------------------------------------

    def run(self) -> None:
        actions = {
            "1": ("See all restaurants", self.show_all),
            "2": ("Open one restaurant", self.open_one),
            "3": ("Search", self.search),
            "4": ("Add a restaurant", self.add),
            "5": ("Edit a restaurant", self.edit),
            "6": ("Delete a restaurant", self.delete),
            "7": ("Undo the last change", self.undo),
            "8": ("Exit", None),
        }
        while True:
            self.say(f"\n{LINE}\n  CONNOISSEUR COMPANION: RESTAURANT MANAGER\n"
                     f"  {len(self.db)} restaurants on file\n{LINE}")
            for key, (title, _) in actions.items():
                self.say(f"  {key}. {title}")
            choice = self.ask("Choose 1 to 8: ").strip()
            if choice not in actions:
                self.say("Please type a number from 1 to 8.")
                continue
            title, action = actions[choice]
            if action is None:
                self.say("Goodbye. Your changes are saved.")
                return
            self.say(f"\n--- {title} ---")
            action()

    # -- looking (never changes anything) -----------------------------------------------------

    def show_all(self) -> None:
        for start in range(0, len(self.db.records), PAGE_SIZE):
            self._show_table(self.db.records[start : start + PAGE_SIZE], heading=start == 0)
            remaining = len(self.db.records) - start - PAGE_SIZE
            if remaining > 0:
                reply = self.ask(f"{remaining} more. Press Enter to continue, or type q to stop: ")
                if reply.strip().lower() == "q":
                    return

    def open_one(self) -> None:
        record = self._choose_restaurant()
        if record:
            self._show_card(record)

    def search(self) -> None:
        words = self.ask("What are you looking for? (for example: tacos Santa Monica) ").strip()
        found = self.db.search(words)
        if not found:
            self.say("Nothing matches. Try fewer words.")
            return
        self.say(f"{len(found)} found:")
        self._show_table(found[:PAGE_SIZE])
        if len(found) > PAGE_SIZE:
            self.say(f"Showing the first {PAGE_SIZE}. Add another word to narrow it down.")

    # -- changing (always behind the security check) ------------------------------------------

    def add(self) -> None:
        self.say("Paste a description of the restaurant. Press Enter on an empty line when done.")
        description = self._read_paragraph()
        if not description:
            self.say("Nothing was typed, so nothing was added.")
            return
        self.say("Reading the description and filling in the card...")
        try:
            entry = self.structure(description)
        except StructuringError as problem:
            self.say(str(problem))
            return
        card = entry.card.model_dump()
        if entry.note:
            self.say(entry.note)
        self.say(f"Filled in by: {entry.reader}")
        self._show_card(card)
        unsure = entry.boxes_to_check()
        if unsure:
            self.say(f"Please check: {', '.join(unsure)}. These words were not found in your text.")
        same_name = [r for r in self.db.records if r["name"].lower() == card["name"].lower()]
        if same_name:
            self.say(f'Note: "{card["name"]}" is already on file (ID {same_name[0]["itemId"]}).')
        if self._confirmed(f'ADD "{card["name"]}" to the file'):
            saved = self.db.add(entry.card)
            self.say(f'Saved. "{saved["name"]}" is restaurant {saved["itemId"]}.')

    def edit(self) -> None:
        record = self._choose_restaurant()
        if not record:
            return
        self._show_card(record, numbered=True)
        fields = list(FIELD_LABELS)
        choice = self.ask(f"Which box do you want to change? (1 to {len(fields)}, Enter to cancel) ").strip()
        if not choice.isdigit() or not 1 <= int(choice) <= len(fields):
            self.say("Nothing was changed.")
            return
        field = fields[int(choice) - 1]
        hint = ""
        if field in LIST_FIELDS:
            hint = " Separate entries with a semicolon (;), or type none."
        elif field in OPTIONAL_FIELDS:
            hint = " Type none to leave it empty."
        self.say(f"{FIELD_LABELS[field]} is now: {self._as_text(field, record.get(field))}")
        typed = self.ask(f"New value?{hint} ")
        if not typed.strip():
            self.say("Nothing was changed.")
            return
        value = parse_value(field, typed)
        try:
            checked = RestaurantDatabase._validated({**record, field: value})
        except ValidationError as error:
            self.say("That cannot be saved: " + " ".join(explain_problems(error)))
            return
        self.say(f"  Before: {self._as_text(field, record.get(field))}")
        self.say(f"  After:  {self._as_text(field, checked[field])}")
        if self._confirmed(f'CHANGE "{record["name"]}"'):
            self.db.update(record["itemId"], {field: checked[field]})
            self.say("Saved.")

    def delete(self) -> None:
        record = self._choose_restaurant()
        if not record:
            return
        self._show_card(record)
        if self._confirmed(f'DELETE "{record["name"]}" from the file'):
            self.db.delete(record["itemId"])
            self.say(f'"{record["name"]}" was deleted. Choose 7 in the menu if you want it back.')

    def undo(self) -> None:
        history = self.db.history()
        if not history:
            self.say("There is nothing to undo.")
            return
        last = history[-1]
        name = (last["after"] or last["before"])["name"]
        what = {"add": "adding", "edit": "the edit to", "delete": "deleting"}[last["action"]]
        if self._confirmed(f'UNDO {what} "{name}"'):
            self.db.undo()
            self.say("Done. The last change was reversed.")

    # -- helpers ------------------------------------------------------------------------------

    def _confirmed(self, action: str) -> bool:
        self.say(f"\n!! SECURITY CHECK: you are about to {action}.")
        if self.ask('Type "yes" to go ahead, anything else to cancel: ').strip().lower() == "yes":
            return True
        self.say("Cancelled. Nothing was changed.")
        return False

    def _read_paragraph(self) -> str:
        lines: List[str] = []
        while True:
            line = self.ask("> ")
            if not line.strip():
                return " ".join(lines).strip()
            lines.append(line.strip())

    def _choose_restaurant(self) -> Optional[dict]:
        typed = self.ask("Type its ID number or part of its name: ").strip()
        if not typed:
            self.say("Nothing was chosen.")
            return None
        if typed.isdigit():
            record = self.db.get(int(typed))
            if record is None:
                self.say(f"There is no restaurant with ID {typed}.")
            return record
        matches = [r for r in self.db.records if typed.lower() in r["name"].lower()]
        if len(matches) == 1:
            return matches[0]
        if not matches:
            self.say(f'No restaurant name contains "{typed}".')
            return None
        self.say(f"{len(matches)} names contain that. Please use the ID number:")
        self._show_table(matches[:PAGE_SIZE])
        return self._choose_restaurant()

    def _show_table(self, records: List[dict], heading: bool = True) -> None:
        if heading:
            self.say(f"  {'ID':<9}{'Name':<30}{'Where':<20}{'Rating':<8}Price")
        for r in records:
            name = textwrap.shorten(r["name"], 28, placeholder="..")
            where = textwrap.shorten(r["location"], 18, placeholder="..")
            rating = "-" if r.get("rating") is None else r["rating"]
            self.say(f"  {r.get('itemId', '-')!s:<9}{name:<30}{where:<20}{rating!s:<8}{dollars(r.get('price_range'))}")

    def _show_card(self, record: dict, numbered: bool = False) -> None:
        if record.get("itemId"):
            self.say(f"  Restaurant {record['itemId']}")
        for number, (field, label) in enumerate(FIELD_LABELS.items(), start=1):
            lead = f"{number:>2}. " if numbered else ""
            text = self._as_text(field, record.get(field))
            self.say(textwrap.fill(
                f"  {lead}{label + ':':<24}{text}", 92, subsequent_indent=" " * (26 + len(lead))
            ))

    @staticmethod
    def _as_text(field: str, value) -> str:
        if value is None or value == [] or isinstance(value, str) and SAYS_NOTHING.fullmatch(value):
            return "none" if field in LIST_FIELDS else "not mentioned"
        if field == "price_range":
            return dollars(value)
        if isinstance(value, list):
            return "; ".join(value)
        return str(value)


def main(arguments=None) -> int:
    parser = argparse.ArgumentParser(description="Browse and edit the restaurant file.")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE, help="restaurant JSON file to open")
    options = parser.parse_args(arguments)
    try:
        RestaurantManager(RestaurantDatabase(options.file)).run()
    except DatabaseError as problem:
        print(problem, file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nGoodbye. Your changes are saved.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
