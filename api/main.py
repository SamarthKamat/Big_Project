"""The website's back office.

It does three jobs: it reads new descriptions (with the AI, when a key is set up), it looks after
each visitor's practice copy of the data, and it runs the practice terminal. It also serves the
website itself, so one command is enough to run everything on your own computer:

    uvicorn api.main:app --reload      then open http://localhost:8000
"""

from __future__ import annotations

import json
import os
import time
from collections import OrderedDict, defaultdict, deque
from pathlib import Path
from typing import Annotated, Any, Dict, List

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from api.desks import PracticeDesks
from api.terminal import replay
from connoisseur.entry import BUILT_IN_READER, NewEntry, StructuringError, new_data_entry_process
from connoisseur.evidence import findings_to_dict
from connoisseur.llm import get_client
from connoisseur.schema import explain_problems
from connoisseur.store import DatabaseError
from connoisseur.structuring import MAX_DESCRIPTION_LENGTH

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("DATA_DIR", ROOT / "data"))
RESTAURANTS = DATA / "structured_restaurant_data.json"
REVIEWS = DATA / "augmented_user_review.json"
SITE = ROOT / "site"

AI_DAILY_LIMIT = int(os.environ.get("AI_DAILY_LIMIT", "200"))
READS_PER_MINUTE = 12  # per visitor address, so nobody can run up the bill


def ids_used_by_reviews() -> set:
    if not REVIEWS.exists():
        return set()
    return {int(r["itemId"]) for r in json.loads(REVIEWS.read_text("utf-8")) if r.get("itemId")}


ai = get_client()
desks = PracticeDesks(RESTAURANTS, reserved_ids=ids_used_by_reviews())

app = FastAPI(
    title="Connoisseur Companion",
    description="Reads restaurant descriptions into tidy cards and manages a practice copy of the data.",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "X-Visitor"],
)


# -- errors, always as one plain sentence -------------------------------------------------------

@app.exception_handler(HTTPException)
def show_error(request: Request, error: HTTPException):
    return JSONResponse({"error": error.detail}, status_code=error.status_code)


@app.exception_handler(RequestValidationError)
def show_bad_request(request: Request, error: RequestValidationError):
    first = error.errors()[0]
    where = " > ".join(str(part) for part in first["loc"][1:])
    return JSONResponse({"error": f"The request was not understood: {where}: {first['msg']}."}, status_code=422)


@app.exception_handler(ValidationError)
def show_bad_card(request: Request, error: ValidationError):
    return JSONResponse({"error": " ".join(explain_problems(error))}, status_code=422)


@app.exception_handler(DatabaseError)
def show_database_error(request: Request, error: DatabaseError):
    return JSONResponse({"error": str(error)}, status_code=404)


# -- who is asking, and how often ---------------------------------------------------------------

def visitor_code(x_visitor: Annotated[str, Header(pattern=r"^[A-Za-z0-9-]{16,64}$")]) -> str:
    """A random code made up by the visitor's browser. It holds no personal information."""
    return x_visitor


Visitor = Annotated[str, Depends(visitor_code)]
recent_reads: Dict[str, deque] = defaultdict(deque)


def limit_reads(request: Request) -> None:
    address = (
        request.headers.get("cf-connecting-ip")
        or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        or (request.client.host if request.client else "unknown")
    )
    now, times = time.monotonic(), recent_reads[address]
    while times and now - times[0] > 60:
        times.popleft()
    if len(times) >= READS_PER_MINUTE:
        raise HTTPException(429, "That is a lot of descriptions in one minute. Please wait a moment.")
    times.append(now)
    if len(recent_reads) > 5000:
        recent_reads.clear()


# -- reading descriptions -----------------------------------------------------------------------

class Reader:
    """Remembers recent answers and keeps count, so the AI is never paid twice for the same text."""

    def __init__(self, client, daily_limit: int):
        self.client = client
        self.daily_limit = daily_limit
        self.remembered: "OrderedDict[str, NewEntry]" = OrderedDict()
        self.day, self.used = "", 0

    @property
    def label(self) -> str:
        return self.client.label if self.client else BUILT_IN_READER

    def __call__(self, description: str) -> NewEntry:
        key = " ".join(description.split())
        if key in self.remembered:
            self.remembered.move_to_end(key)
            return self.remembered[key]
        today = time.strftime("%Y-%m-%d", time.gmtime())
        if today != self.day:
            self.day, self.used = today, 0
        use_ai = self.client is not None and self.used < self.daily_limit
        self.used += use_ai
        entry = new_data_entry_process(description, self.client, use_ai)
        if self.client and not use_ai:
            entry.note = "Today's AI allowance is used up, so the built-in reader was used."
        if entry.reader == self.label:
            self.remembered[key] = entry
            if len(self.remembered) > 200:
                self.remembered.popitem(last=False)
        return entry


read = Reader(ai, AI_DAILY_LIMIT)


class Description(BaseModel):
    description: str = Field(max_length=MAX_DESCRIPTION_LENGTH + 500)


class Card(BaseModel):
    card: Dict[str, Any]
    confirmed: bool = False


class Confirmation(BaseModel):
    confirmed: bool = False


class TypedLines(BaseModel):
    typed: List[Annotated[str, Field(max_length=MAX_DESCRIPTION_LENGTH + 500)]] = Field(max_length=150)


def require_confirmation(confirmed: bool) -> None:
    """The same rule as in the command-line app: nothing changes without an explicit yes."""
    if not confirmed:
        raise HTTPException(409, "Please confirm this change first. Nothing was changed.")


@app.get("/api/health")
def health():
    return {"ok": True, "reader": read.label, "uses_ai": ai is not None}


@app.post("/api/read", dependencies=[Depends(limit_reads)])
def read_description(body: Description):
    """Fill in a card from a description. Nothing is saved."""
    try:
        entry = read(body.description)
    except StructuringError as problem:
        raise HTTPException(422, str(problem)) from problem
    return {
        "card": entry.card.model_dump(),
        "findings": findings_to_dict(entry.findings),
        "check": entry.boxes_to_check(),
        "reader": entry.reader,
        "uses_ai": entry.reader != BUILT_IN_READER,
        "note": entry.note,
        "steps": [{"role": s.role, "output": s.output, "problems": s.problems} for s in entry.steps],
    }


# -- the practice desk --------------------------------------------------------------------------

def desk_view(db) -> dict:
    changes = []
    for entry in db.history():
        card = entry["after"] or entry["before"]
        changes.append({"action": entry["action"], "itemId": card["itemId"], "name": card["name"], "time": entry["time"]})
    return {"restaurants": db.records, "changes": changes}


@app.get("/api/desk")
def see_desk(visitor: Visitor):
    return desk_view(desks.open(visitor))


@app.post("/api/desk/restaurants", status_code=201)
def add_restaurant(body: Card, visitor: Visitor):
    require_confirmation(body.confirmed)
    with desks.lock:
        db = desks.open_for_changes(visitor)
        saved = db.add(body.card)
    return {"saved": saved, **desk_view(db)}


@app.put("/api/desk/restaurants/{item_id}")
def edit_restaurant(item_id: int, body: Card, visitor: Visitor):
    require_confirmation(body.confirmed)
    with desks.lock:
        db = desks.open_for_changes(visitor)
        saved = db.update(item_id, body.card)
    return {"saved": saved, **desk_view(db)}


@app.delete("/api/desk/restaurants/{item_id}")
def delete_restaurant(item_id: int, visitor: Visitor, confirmed: bool = False):
    require_confirmation(confirmed)
    with desks.lock:
        db = desks.open_for_changes(visitor)
        db.delete(item_id)
    return desk_view(db)


@app.post("/api/desk/undo")
def undo_last_change(body: Confirmation, visitor: Visitor):
    require_confirmation(body.confirmed)
    with desks.lock:
        db = desks.open_for_changes(visitor)
        if db.undo() is None:
            raise HTTPException(409, "There is nothing to undo.")
    return desk_view(db)


@app.post("/api/desk/reset")
def reset_desk(visitor: Visitor):
    with desks.lock:
        desks.reset(visitor)
    return desk_view(desks.open(visitor))


@app.post("/api/terminal")
def use_terminal(body: TypedLines, request: Request):
    def limited_read(description: str) -> NewEntry:
        if " ".join(description.split()) not in read.remembered:
            limit_reads(request)
        return read(description)

    return replay(body.typed, RESTAURANTS, limited_read, desks.reserved_ids)


# -- the website itself -------------------------------------------------------------------------

if SITE.exists():
    app.mount("/", StaticFiles(directory=SITE, html=True), name="site")
else:
    @app.get("/")
    def no_site():
        return Response("The website files are missing.", status_code=404)
