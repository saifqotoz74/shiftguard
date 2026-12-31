from __future__ import annotations

from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import engine
from .config import WEB
from .db import connect, init
from .rules import JURISDICTIONS, VIOLATION_TYPES
from .seed import seed as seed_demo

app = FastAPI(title="Shiftguard", version="0.1.0", docs_url="/api/docs")


def db():
    conn = connect()
    init(conn)
    return conn


@app.get("/api/overview")
def overview():
    conn = db()
    data = engine.summary(conn)
    return {**data, "jurisdictions": JURISDICTIONS}


@app.get("/api/violations")
def violations(kind: str | None = None, location: int | None = None):
    conn = db()
    data = engine.summary(conn)
    rows = data["violations"]
    if kind and kind != "all":
        rows = [r for r in rows if r["type"] == kind]
    if location:
        rows = [r for r in rows if r["location_id"] == location]
    return {"violations": rows, "types": VIOLATION_TYPES}


@app.get("/api/locations")
def locations():
    conn = db()
    out = []
    for l in conn.execute("SELECT * FROM locations ORDER BY name"):
        d = dict(l)
        d["employees"] = conn.execute("SELECT COUNT(*) c FROM employees WHERE location_id=?", (l["id"],)).fetchone()["c"]
        d["schedules"] = [dict(s) for s in conn.execute(
            "SELECT id, week_start, posted_at FROM schedules WHERE location_id=? ORDER BY week_start", (l["id"],))]
        d["exposure"] = conn.execute("SELECT ROUND(COALESCE(SUM(exposure),0),2) e FROM violations WHERE location_id=?",
                                     (l["id"],)).fetchone()["e"]
        out.append(d)
    return {"locations": out}


@app.post("/api/run")
def run():
    conn = db()
    return engine.audit_all(conn)


@app.get("/api/schedules/{schedule_id}/report", response_class=PlainTextResponse)
def report(schedule_id: int):
    conn = db()
    sched = conn.execute(
        """SELECT s.*, l.name AS location_name, l.jurisdiction FROM schedules s JOIN locations l ON l.id=s.location_id
           WHERE s.id=?""", (schedule_id,)).fetchone()
    if not sched:
        raise HTTPException(404, "schedule not found")
    rule = JURISDICTIONS.get(sched["jurisdiction"], {})
    rows = conn.execute(
        """SELECT v.*, e.name AS employee FROM violations v LEFT JOIN employees e ON e.id=v.employee_id
           WHERE v.schedule_id=? ORDER BY v.exposure DESC""", (schedule_id,)).fetchall()
    lines = [
        f"# Compliance report — {sched['location_name']}, week of {sched['week_start']}",
        "",
        f"Jurisdiction: {rule.get('name', sched['jurisdiction'])}  ",
        f"Source: {rule.get('source', '')}  ",
        f"Schedule posted: {sched['posted_at'] or 'not recorded'}  ",
        "",
        f"Findings: {len(rows)} · exposure ${sum(r['exposure'] for r in rows):,.2f}",
        "",
    ]
    for r in rows:
        lines.append(f"- **{r['type']}** ({r['severity']}) — {r['detail']} Exposure: ${r['exposure']:,.2f}")
    lines += ["", f"Rule note: {rule.get('source_note', '')}"]
    return "\n".join(lines)


@app.post("/api/import")
async def upload(file: UploadFile):
    conn = db()
    text = (await file.read()).decode("utf-8", "ignore")
    try:
        result = engine.import_schedule_csv(conn, text)
    except (ValueError, KeyError) as exc:
        raise HTTPException(400, str(exc))
    engine.audit_all(conn)
    return result


@app.post("/api/seed")
def seed():
    conn = db()
    result = seed_demo(conn)
    engine.audit_all(conn)
    return result


@app.get("/api/events")
def events(limit: int = 100):
    conn = db()
    return {"events": [dict(r) for r in conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))]}


@app.get("/")
def index():
    return FileResponse(Path(WEB) / "index.html")


app.mount("/static", StaticFiles(directory=str(WEB)), name="static")
