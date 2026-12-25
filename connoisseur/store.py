"""The filing cabinet: a JSON file of restaurant cards, handled carefully.

Four safety habits protect the data:

1. Every card is checked against the rules before it is written.
2. A save goes to a new file first and then replaces the old one in a single step,
   so a crash half-way can never leave a half-written file.
3. The version before each save is kept next to it as a backup.
4. Every change is written to a change log, which is what makes "undo" possible.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional

from .schema import Restaurant

FIRST_ID = 1000001  # the course numbers restaurants from here so they line up with the user reviews


class DatabaseError(RuntimeError):
    """Something is wrong with the data file. The message is written for the person using the app."""


class RestaurantDatabase:
    def __init__(self, path, reserved_ids: Iterable[int] = ()):
        self.path = Path(path)
        self.backup_path = self.path.with_name(self.path.stem + ".backup.json")
        self.log_path = self.path.with_name(self.path.stem + ".changes.jsonl")
        self.reserved_ids = set(reserved_ids)
        self.records: List[dict] = self._load()

    # -- reading ------------------------------------------------------------------------------

    def _load(self) -> List[dict]:
        if not self.path.exists():
            raise DatabaseError(f"The data file {self.path} was not found.")
        try:
            records = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise DatabaseError(
                f"The data file {self.path.name} is damaged (line {error.lineno}). "
                f"The last good version is kept in {self.backup_path.name}."
            ) from error
        if not isinstance(records, list):
            raise DatabaseError(f"{self.path.name} should contain a list of restaurants.")
        return records

    def __len__(self) -> int:
        return len(self.records)

    def get(self, item_id: int) -> Optional[dict]:
        return next((r for r in self.records if r.get("itemId") == item_id), None)

    def search(self, words: str) -> List[dict]:
        """Restaurants whose card contains every word typed, in any box."""
        wanted = words.lower().split()
        if not wanted:
            return []
        return [
            r for r in self.records
            if all(word in json.dumps(list(r.values()), ensure_ascii=False).lower() for word in wanted)
        ]

    # -- writing ------------------------------------------------------------------------------

    def add(self, card) -> dict:
        record = self._validated(card)
        record["itemId"] = self._next_id()
        self._commit(self.records + [record], "add", before=None, after=record)
        return record

    def update(self, item_id: int, changes: dict) -> dict:
        before = self._must_get(item_id)
        merged = {**before, **{k: v for k, v in changes.items() if k in Restaurant.model_fields}}
        after = {**before, **self._validated(merged)}
        records = [after if r is before else r for r in self.records]
        self._commit(records, "edit", before=before, after=after)
        return after

    def delete(self, item_id: int) -> dict:
        before = self._must_get(item_id)
        records = [r for r in self.records if r is not before]
        self._commit(records, "delete", before=before, after=None)
        return before

    def undo(self) -> Optional[dict]:
        """Reverse the most recent change that has not been undone. Returns its log entry."""
        history = self.history()
        if not history:
            return None
        last = history[-1]
        before, after = last["before"], last["after"]
        if before is None:  # it was an add
            records = [r for r in self.records if r["itemId"] != after["itemId"]]
        elif after is None:  # it was a delete, put the card back where it was
            records = sorted(self.records + [before], key=lambda r: r["itemId"])
        else:  # it was an edit
            records = [before if r["itemId"] == before["itemId"] else r for r in self.records]
        self._commit(records, "undo", before=after, after=before, undoes=last["change"])
        return last

    def history(self) -> List[dict]:
        """Changes still in effect, oldest first."""
        entries = self._log_entries()
        undone = {e["undoes"] for e in entries if e["action"] == "undo"}
        return [e for e in entries if e["action"] != "undo" and e["change"] not in undone]

    # -- plumbing -----------------------------------------------------------------------------

    def _must_get(self, item_id: int) -> dict:
        record = self.get(item_id)
        if record is None:
            raise DatabaseError(f"There is no restaurant with ID {item_id}.")
        return record

    @staticmethod
    def _validated(card) -> dict:
        if isinstance(card, Restaurant):
            return card.model_dump()
        return Restaurant.model_validate(card).model_dump()

    def _next_id(self) -> int:
        """Never hand out an old number again: reviews point at restaurants by ID, so a reused
        number would attach a deleted restaurant's reviews to a new one."""
        used = {r["itemId"] for r in self.records if "itemId" in r} | self.reserved_ids
        for entry in self._log_entries():
            for card in (entry["before"], entry["after"]):
                if card:
                    used.add(card["itemId"])
        return max(used, default=FIRST_ID - 1) + 1

    def _log_entries(self) -> List[dict]:
        if not self.log_path.exists():
            return []
        lines = self.log_path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines if line.strip()]

    def _commit(self, records, action, before, after, undoes=None) -> None:
        change = len(self._log_entries()) + 1
        self._write_safely(records)
        self.records = records
        entry = {
            "change": change,
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "action": action,
            "undoes": undoes,
            "before": before,
            "after": after,
        }
        with open(self.log_path, "a", encoding="utf-8") as log:
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def _write_safely(self, records) -> None:
        shutil.copy2(self.path, self.backup_path)
        handle, temp_name = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as temp:
                json.dump(records, temp, indent=4, ensure_ascii=False)
                temp.flush()
                os.fsync(temp.fileno())
            shutil.copymode(self.path, temp_name)
            os.replace(temp_name, self.path)
        except BaseException:
            Path(temp_name).unlink(missing_ok=True)
            raise
