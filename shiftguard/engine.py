"""The audit: does this schedule meet the notice, change and rest rules?"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta

from .db import now
from .rules import JURISDICTIONS, VIOLATION_TYPES


def _dt(day: str, clock: str) -> datetime:
    return datetime.fromisoformat(f"{day}T{clock}")


def _hours(a: datetime, b: datetime) -> float:
    return (b - a).total_seconds() / 3600.0


def audit_schedule(conn, schedule_id: int) -> dict:
    sched = conn.execute(
        """SELECT s.*, l.jurisdiction, l.name AS location_name FROM schedules s
           JOIN locations l ON l.id=s.location_id WHERE s.id=?""", (schedule_id,)).fetchone()
    if not sched:
        raise ValueError("schedule not found")
    rule = JURISDICTIONS.get(sched["jurisdiction"])
    if not rule:
        raise ValueError(f"no rules configured for {sched['jurisdiction']}")
    conn.execute("DELETE FROM violations WHERE schedule_id=?", (schedule_id,))
    week_start = date.fromisoformat(sched["week_start"])
    posted = datetime.fromisoformat(sched["posted_at"]) if sched["posted_at"] else None
    notice_deadline = datetime.combine(week_start - timedelta(days=rule["notice_days"]), datetime.min.time())
    findings = []

    # 1. Was the schedule posted with enough notice?
    if posted and posted > notice_deadline:
        late_days = (posted.date() - notice_deadline.date()).days
        findings.append({
            "type": "late_posting",
            "severity": "high" if late_days >= 7 else "medium",
            "exposure": 0.0,
            "detail": (
                f"Schedule for the week of {week_start.isoformat()} was posted {posted.date().isoformat()}, "
                f"{late_days} day(s) inside the {rule['notice_days']}-day notice period. Every change to it after "
                f"posting can carry a premium."
            ),
        })

    shifts = [dict(r) for r in conn.execute(
        """SELECT sh.*, e.name AS employee, e.hourly_rate FROM shifts sh
           JOIN employees e ON e.id=sh.employee_id WHERE sh.schedule_id=? ORDER BY e.name, sh.work_date, sh.start_time""",
        (schedule_id,))]
    by_employee: dict[int, list[dict]] = {}
    for sh in shifts:
        by_employee.setdefault(sh["employee_id"], []).append(sh)

    for employee_id, list_of_shifts in by_employee.items():
        for sh in list_of_shifts:
            emp = sh["employee"]
            # 2. Shift changed after the schedule was posted.
            changed = (sh["original_start"] and sh["original_start"] != sh["start_time"]) or (
                sh["original_end"] and sh["original_end"] != sh["end_time"])
            if changed:
                if rule.get("change_premium_max"):
                    exposure = float(rule["change_premium_max"])
                    basis = f"statutory maximum of ${exposure:,.0f} per changed shift"
                else:
                    hours = _hours(_dt(sh["work_date"], sh["start_time"]), _dt(sh["work_date"], sh["end_time"]))
                    exposure = round(hours * float(rule.get("predictability_hours", 1.0)) * (sh["hourly_rate"] or 0), 2)
                    basis = f"{rule.get('predictability_hours', 1)} hour of predictability pay at ${sh['hourly_rate'] or 0:,.2f}/hour"
                findings.append({
                    "type": "change_after_posting",
                    "severity": "high",
                    "exposure": exposure,
                    "employee_id": employee_id,
                    "shift_id": sh["id"],
                    "detail": (
                        f"{emp}: shift on {sh['work_date']} was posted as "
                        f"{sh['original_start'] or sh['start_time']}-{sh['original_end'] or sh['end_time']} and worked as "
                        f"{sh['start_time']}-{sh['end_time']}. Exposure: {basis}."
                    ),
                })

        # 3. Rest between consecutive shifts.
        ordered = sorted(list_of_shifts, key=lambda s: (s["work_date"], s["start_time"]))
        for prev, nxt in zip(ordered, ordered[1:]):
            prev_end = _dt(prev["work_date"], prev["end_time"])
            next_start = _dt(nxt["work_date"], nxt["start_time"])
            if next_start <= prev_end:
                continue
            rest = _hours(prev_end, next_start)
            if rest >= rule["min_rest_hours"]:
                continue
            if rule.get("clopening_premium") and nxt["consented"]:
                exposure = float(rule["clopening_premium"])
                kind = "clopening"
                detail = (
                    f"{nxt['employee']}: {rest:.1f} hours between the shift ending {prev['work_date']} {prev['end_time']} "
                    f"and the shift starting {nxt['work_date']} {nxt['start_time']}. Consented, so the "
                    f"${exposure:,.0f} premium is owed."
                )
            elif rule.get("clopening_premium") and not nxt["consented"]:
                exposure = float(rule["clopening_premium"])
                kind = "no_consent_clopening"
                detail = (
                    f"{nxt['employee']}: {rest:.1f} hours between shifts, under the {rule['min_rest_hours']}-hour minimum, "
                    f"with no recorded consent. This is a violation independent of the premium."
                )
            else:
                multiplier = float(rule.get("clopening_multiplier", 1.25))
                hours = _hours(_dt(nxt["work_date"], nxt["start_time"]), _dt(nxt["work_date"], nxt["end_time"]))
                exposure = round(hours * (nxt["hourly_rate"] or 0) * (multiplier - 1), 2)
                kind = "clopening"
                detail = (
                    f"{nxt['employee']}: {rest:.1f} hours between shifts, under the {rule['min_rest_hours']}-hour minimum. "
                    f"The shift is owed at {multiplier}x pay: {exposure:,.2f} extra."
                )
            findings.append({
                "type": kind, "severity": "high", "exposure": exposure,
                "employee_id": nxt["employee_id"], "shift_id": nxt["id"], "detail": detail,
            })

    fine_per = float(rule.get("fine_per_offense") or 0)
    stored_exposure = 0.0
    for f in findings:
        exposure = f["exposure"] + (fine_per if fine_per and f["type"] != "late_posting" else 0)
        conn.execute(
            """INSERT INTO violations (shift_id, schedule_id, employee_id, location_id, jurisdiction, type, severity,
               exposure, detail, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (f.get("shift_id"), schedule_id, f.get("employee_id"), sched["location_id"], sched["jurisdiction"],
             f["type"], f["severity"], round(exposure, 2), f["detail"], now()),
        )
        stored_exposure += round(exposure, 2)
    conn.commit()
    return {
        "schedule_id": schedule_id,
        "location": sched["location_name"],
        "week_start": sched["week_start"],
        "jurisdiction": sched["jurisdiction"],
        "violations": len(findings),
        "exposure": round(stored_exposure, 2),
    }


def audit_all(conn) -> dict:
    ids = [r["id"] for r in conn.execute("SELECT id FROM schedules ORDER BY week_start")]
    results = [audit_schedule(conn, i) for i in ids]
    return {"schedules": len(results), "violations": sum(r["violations"] for r in results),
            "exposure": round(sum(r["exposure"] for r in results), 2)}


def summary(conn) -> dict:
    rows = [dict(r) for r in conn.execute(
        """SELECT v.*, e.name AS employee, l.name AS location_name, s.week_start
           FROM violations v LEFT JOIN employees e ON e.id=v.employee_id
           JOIN locations l ON l.id=v.location_id JOIN schedules s ON s.id=v.schedule_id
           ORDER BY v.exposure DESC""")]
    by_type: dict[str, dict] = {}
    for r in rows:
        b = by_type.setdefault(r["type"], {"type": r["type"], "count": 0, "exposure": 0.0})
        b["count"] += 1
        b["exposure"] = round(b["exposure"] + r["exposure"], 2)
    by_loc: dict[str, dict] = {}
    for r in rows:
        b = by_loc.setdefault(r["location_name"], {"location": r["location_name"], "jurisdiction": r["jurisdiction"],
                                                   "count": 0, "exposure": 0.0})
        b["count"] += 1
        b["exposure"] = round(b["exposure"] + r["exposure"], 2)
    return {
        "totals": {
            "violations": len(rows),
            "exposure": round(sum(r["exposure"] for r in rows), 2),
            "schedules": conn.execute("SELECT COUNT(*) c FROM schedules").fetchone()["c"],
            "locations": conn.execute("SELECT COUNT(*) c FROM locations").fetchone()["c"],
        },
        "violations": rows,
        "by_type": sorted(by_type.values(), key=lambda x: -x["exposure"]),
        "by_location": sorted(by_loc.values(), key=lambda x: -x["exposure"]),
        "types": VIOLATION_TYPES,
    }


def import_schedule_csv(conn, text: str) -> dict:
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        raise ValueError("empty file")
    made = 0
    for row in rows:
        loc = conn.execute("SELECT * FROM locations WHERE name=?", (row["location"],)).fetchone()
        if not loc:
            cur = conn.execute("INSERT INTO locations (name, city, jurisdiction, created_at) VALUES (?,?,?,?)",
                               (row["location"], row.get("city", ""), row.get("jurisdiction", "NYC"), now()))
            loc = conn.execute("SELECT * FROM locations WHERE id=?", (cur.lastrowid,)).fetchone()
        emp = conn.execute("SELECT * FROM employees WHERE location_id=? AND name=?", (loc["id"], row["employee"])).fetchone()
        if not emp:
            cur = conn.execute("INSERT INTO employees (location_id, name, role, hourly_rate, created_at) VALUES (?,?,?,?,?)",
                               (loc["id"], row["employee"], row.get("role", ""), float(row.get("hourly_rate") or 0), now()))
            emp = conn.execute("SELECT * FROM employees WHERE id=?", (cur.lastrowid,)).fetchone()
        sched = conn.execute("SELECT * FROM schedules WHERE location_id=? AND week_start=?",
                             (loc["id"], row["week_start"])).fetchone()
        if not sched:
            cur = conn.execute("INSERT INTO schedules (location_id, week_start, posted_at, source, created_at) VALUES (?,?,?,?,?)",
                               (loc["id"], row["week_start"], row.get("posted_at", ""), "csv", now()))
            sched = conn.execute("SELECT * FROM schedules WHERE id=?", (cur.lastrowid,)).fetchone()
        conn.execute(
            """INSERT INTO shifts (schedule_id, employee_id, work_date, start_time, end_time, original_start, original_end,
               consented, on_call) VALUES (?,?,?,?,?,?,?,?,?)""",
            (sched["id"], emp["id"], row["work_date"], row["start_time"], row["end_time"],
             row.get("original_start") or None, row.get("original_end") or None,
             1 if str(row.get("consented", "")).lower() in {"1", "true", "yes", "y"} else 0,
             1 if str(row.get("on_call", "")).lower() in {"1", "true", "yes", "y"} else 0),
        )
        made += 1
    conn.commit()
    return {"shifts": made}
