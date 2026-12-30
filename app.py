"""Sahulat: Home service booking requests with status tracking."""
import os, secrets, time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Security
from fastapi.responses import FileResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import JSON, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

ROOT = Path(__file__).parent
URL = os.getenv("DATABASE_URL") or f"sqlite:///{ROOT / 'data.db'}"
for prefix in ("postgres://", "postgresql://"):
    if URL.startswith(prefix):
        URL = "postgresql+psycopg://" + URL[len(prefix):]
engine = create_engine(URL, pool_pre_ping=True,
                       connect_args={"check_same_thread": False} if URL.startswith("sqlite") else {})


class Base(DeclarativeBase):
    pass


class Record(Base):
    __tablename__ = "records"
    id: Mapped[int] = mapped_column(primary_key=True)
    app: Mapped[str] = mapped_column(String(20), index=True)
    ref: Mapped[str] = mapped_column(String(24), unique=True)
    status: Mapped[str] = mapped_column(String(30))
    data: Mapped[dict] = mapped_column(JSON)
    created: Mapped[str] = mapped_column(String(32))


Base.metadata.create_all(engine)


def has(text, *words):
    padded = " " + "".join(c if c.isalnum() else " " for c in text.lower()) + " "
    return any(f" {w} " in padded for w in words)


class Form(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=2, max_length=80)
    contact: str = Field(min_length=5, max_length=120)


class Booking(Form):
    area: str = Field(min_length=2, max_length=80)
    service: str = Field(pattern="^(AC repair|Plumber|Electrician|Home tutor)$")
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


def booking(d):
    if d["date"] < datetime.now(timezone.utc).date().isoformat():
        raise HTTPException(422, "Date cannot be in the past")
    try:
        datetime.strptime(d["date"], "%Y-%m-%d")
    except ValueError:
        raise HTTPException(422, "Invalid date")
    return "Requested"


APPS = {
    "sahulat": (Booking, booking, ["Requested", "Confirmed", "Completed", "Cancelled"]),
}

api = FastAPI(title="Sahulat")
key_header = APIKeyHeader(name="X-Admin-Key", auto_error=False)
hits = defaultdict(deque)


def staff(key: str | None = Security(key_header)):
    real = os.getenv("ADMIN_KEY", "")
    if not real:
        raise HTTPException(503, "ADMIN_KEY is not set on the server")
    if not key or not secrets.compare_digest(key.encode(), real.encode()):
        raise HTTPException(401, "Wrong staff key")


def limit(request: Request):
    q, now = hits[request.client.host], time.time()
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= 20:
        raise HTTPException(429, "Too many requests, please wait a minute")
    q.append(now)


def config(name):
    if name not in APPS:
        raise HTTPException(404, "Unknown app")
    return APPS[name]


def row(r):
    return {"id": r.id, "ref": r.ref, "status": r.status, "created": r.created, **r.data}


@api.post("/api/{name}", status_code=201, dependencies=[Depends(limit)])
def create(name: str, body: dict):
    model, logic, _ = config(name)
    try:
        data = model(**body).model_dump()
    except ValueError as e:
        raise HTTPException(422, "; ".join(f"{x['loc'][0]}: {x['msg']}" for x in e.errors()))
    status = logic(data)
    rec = Record(app=name, ref=secrets.token_hex(5).upper(), status=status, data=data,
                 created=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    with Session(engine) as s:
        s.add(rec)
        s.commit()
        return {"ref": rec.ref, "status": rec.status}


@api.get("/api/{name}/track/{ref}", dependencies=[Depends(limit)])
def track(name: str, ref: str):
    config(name)
    with Session(engine) as s:
        r = s.scalar(select(Record).where(Record.app == name, Record.ref == ref.upper()))
        if not r:
            raise HTTPException(404, "Reference not found")
        return {"ref": r.ref, "status": r.status, "created": r.created}


@api.get("/api/{name}", dependencies=[Depends(limit), Depends(staff)])
def list_records(name: str):
    config(name)
    with Session(engine) as s:
        q = select(Record).where(Record.app == name).order_by(Record.id.desc()).limit(200)
        return {"statuses": APPS[name][2], "items": [row(r) for r in s.scalars(q)]}


class Status(BaseModel):
    status: str


@api.patch("/api/{name}/{rid}", dependencies=[Depends(staff)])
def update(name: str, rid: int, body: Status):
    if body.status not in config(name)[2]:
        raise HTTPException(422, "Invalid status")
    with Session(engine) as s:
        r = s.get(Record, rid)
        if not r or r.app != name:
            raise HTTPException(404, "Not found")
        r.status = body.status
        s.commit()
        return row(r)


@api.delete("/api/{name}/{rid}", status_code=204, dependencies=[Depends(staff)])
def delete(name: str, rid: int):
    config(name)
    with Session(engine) as s:
        r = s.get(Record, rid)
        if not r or r.app != name:
            raise HTTPException(404, "Not found")
        s.delete(r)
        s.commit()


@api.get("/style.css")
def style():
    return FileResponse(ROOT / "style.css")


@api.get("/app.js")
def script():
    return FileResponse(ROOT / "app.js")


@api.get("/")
@api.get("/{name}")
def page(name: str = ""):
    if name:
        config(name)
    return FileResponse(ROOT / "index.html")
