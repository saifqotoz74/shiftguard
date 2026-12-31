"""Demo: one NYC fast-food location and one Chicago restaurant, four weeks each."""
from __future__ import annotations

import random
from datetime import date, timedelta

from .db import now


def seed(conn) -> dict:
    rng = random.Random(3)
    locs = [("Delancey Street Burgers", "New York", "NYC"), ("Wabash Taqueria", "Chicago", "CHI")]
    people = {
        "NYC": ["Ana Ruiz", "Devon Pike", "Priya Raman", "Tom Okafor", "Sasha Lindqvist", "Ben Ortiz"],
        "CHI": ["Marisol Alvarez", "Hana Ito", "Luis Ferrer", "Nadia Haddad", "Owen Brady"],
    }
    loc_ids = {}
    for name, city, jur in locs:
        cur = conn.execute("INSERT INTO locations (name, city, jurisdiction, created_at) VALUES (?,?,?,?)",
                           (name, city, jur, now()))
        loc_ids[name] = cur.lastrowid
        for person in people[jur]:
            conn.execute("INSERT INTO employees (location_id, name, role, hourly_rate, created_at) VALUES (?,?,?,?,?)",
                         (cur.lastrowid, person, "crew", round(rng.uniform(16.5, 24.0), 2), now()))
    # Four weeks starting on Mondays.
    start = date.today() - timedelta(days=date.today().weekday() + 28)
    shift_count = 0
    for name, city, jur in locs:
        loc_id = loc_ids[name]
        emps = [dict(r) for r in conn.execute("SELECT * FROM employees WHERE location_id=?", (loc_id,))]
        for week in range(4):
            week_start = start + timedelta(days=7 * week)
            # NYC weeks 3 and 4 posted late; Chicago week 2 late.
            late = (jur == "NYC" and week >= 2) or (jur == "CHI" and week == 1)
            posted = week_start - timedelta(days=14 if not late else 9)
            cur = conn.execute("INSERT INTO schedules (location_id, week_start, posted_at, source, created_at) VALUES (?,?,?,?,?)",
                               (loc_id, week_start.isoformat(), f"{posted.isoformat()}T18:00:00", "seed", now()))
            sched_id = cur.lastrowid
            for day in range(7):
                for emp in emps:
                    if rng.random() > 0.55:
                        continue
                    work_date = week_start + timedelta(days=day)
                    start_time = rng.choice(["07:00", "11:00", "15:00"])
                    end_time = {"07:00": "15:00", "11:00": "19:00", "15:00": "23:00"}[start_time]
                    original_start = original_end = None
                    consented = 0
                    # Planted: late change, and a clopening after a 23:00 close.
                    if rng.random() < 0.12:
                        original_start, original_end = start_time, end_time
                        start_time = "12:00"
                        end_time = "20:00"
                    if start_time == "07:00" and day > 0 and rng.random() < 0.35:
                        consented = 1 if rng.random() < 0.5 else 0
                    conn.execute(
                        """INSERT INTO shifts (schedule_id, employee_id, work_date, start_time, end_time, original_start,
                           original_end, consented, on_call) VALUES (?,?,?,?,?,?,?,?,0)""",
                        (sched_id, emp["id"], work_date.isoformat(), start_time, end_time, original_start, original_end, consented),
                    )
                    shift_count += 1
    conn.commit()
    return {"locations": len(locs), "shifts": shift_count}
