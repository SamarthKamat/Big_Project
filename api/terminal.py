"""The practice terminal: the real command-line app, running inside a web page.

A web page cannot hold a program open while a person thinks. So the page remembers every line the
visitor has typed, sends the whole list each time, and the app is replayed from the start with
those answers until it asks a question that has no answer yet. The visitor sees one continuous
session, and the server keeps nothing between requests.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Callable, List

from connoisseur.cli import RestaurantManager
from connoisseur.store import RestaurantDatabase


class WaitingForAnswer(Exception):
    """Raised when the app asks something the visitor has not answered yet."""


def replay(typed: List[str], original: Path, structure: Callable, reserved_ids=()) -> dict:
    screen: List[str] = []
    answers = iter(typed)

    def ask(prompt: str) -> str:
        try:
            answer = next(answers)
        except StopIteration:
            raise WaitingForAnswer(prompt) from None
        screen.append(prompt + answer)
        return answer

    with tempfile.TemporaryDirectory(prefix="terminal-") as folder:
        copy = Path(folder) / "restaurants.json"
        shutil.copy(original, copy)
        app = RestaurantManager(
            RestaurantDatabase(copy, reserved_ids), structure, ask, lambda text="": screen.append(text)
        )
        try:
            app.run()
            question, finished = "", True
        except WaitingForAnswer as waiting:
            question, finished = str(waiting), False
    return {"screen": "\n".join(screen).lstrip("\n"), "question": question, "finished": finished}
