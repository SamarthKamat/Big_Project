"""Practice desks: every visitor to the website works on a private copy of the data.

The original file is never written to. A visitor's copy is made the first time they change
something, and the oldest copies are cleared away when there are too many.
"""

from __future__ import annotations

import atexit
import hashlib
import shutil
import tempfile
import threading
from pathlib import Path
from typing import Iterable

from connoisseur.store import RestaurantDatabase


class PracticeDesks:
    def __init__(self, original: Path, reserved_ids: Iterable[int] = (), limit: int = 300):
        self.original = Path(original)
        self.reserved_ids = set(reserved_ids)
        self.limit = limit
        self.folder = Path(tempfile.mkdtemp(prefix="practice-desks-"))
        atexit.register(shutil.rmtree, self.folder, ignore_errors=True)  # nothing is left behind when the server stops
        self.lock = threading.Lock()

    def _path(self, visitor: str) -> Path:
        # The visitor's code is scrambled into a safe folder name, so it can never point elsewhere.
        return self.folder / hashlib.sha256(visitor.encode()).hexdigest()[:32] / "restaurants.json"

    def open(self, visitor: str) -> RestaurantDatabase:
        """For reading: the visitor's own copy if they have one, otherwise the original."""
        path = self._path(visitor)
        return RestaurantDatabase(path if path.exists() else self.original, self.reserved_ids)

    def open_for_changes(self, visitor: str) -> RestaurantDatabase:
        path = self._path(visitor)
        if not path.exists():
            self._make_room()
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(self.original, path)
        return RestaurantDatabase(path, self.reserved_ids)

    def reset(self, visitor: str) -> None:
        shutil.rmtree(self._path(visitor).parent, ignore_errors=True)

    def _make_room(self) -> None:
        desks = sorted(self.folder.iterdir(), key=lambda desk: desk.stat().st_mtime)
        for desk in desks[: max(0, len(desks) - self.limit + 1)]:
            shutil.rmtree(desk, ignore_errors=True)
