import pytest

from shiftguard import engine
from shiftguard.db import connect, init
from shiftguard.seed import seed


@pytest.fixture()
def conn():
    c = connect(); init(c); seed(c); engine.audit_all(c); yield c; c.close()


def _sched(conn, jurisdiction, week="2026-01-05", posted="2025-12-20T18:00:00"):
    loc = conn.execute("SELECT id FROM locations WHERE jurisdiction=?", (jurisdiction,)).fetchone()["id"]
    cur = conn.execute("INSERT INTO schedules (location_id, week_start, posted_at, source) VALUES (?,?,?,?)",
                       (loc, week, posted, "test"))
    return cur.lastrowid, loc


def test_late_posting_is_flagged_and_on_time_is_not(conn):
    sid, _ = _sched(conn, "NYC", week="2026-03-02", posted="2026-02-25T18:00:00")  # 5 days notice
    engine.audit_schedule(conn, sid)
    late = conn.execute("SELECT COUNT(*) c FROM violations WHERE schedule_id=? AND type='late_posting'", (sid,)).fetchone()["c"]
    assert late == 1

    sid2, _ = _sched(conn, "NYC", week="2026-03-09", posted="2026-02-20T18:00:00")  # 17 days
    engine.audit_schedule(conn, sid2)
    late2 = conn.execute("SELECT COUNT(*) c FROM violations WHERE schedule_id=? AND type='late_posting'", (sid2,)).fetchone()["c"]
    assert late2 == 0


def test_changed_shift_carries_the_statutory_maximum_in_nyc(conn):
    sid, loc = _sched(conn, "NYC", week="2026-03-16")
    emp = conn.execute("SELECT id, hourly_rate FROM employees WHERE location_id=? LIMIT 1", (loc,)).fetchone()
    conn.execute("""INSERT INTO shifts (schedule_id, employee_id, work_date, start_time, end_time, original_start, original_end)
                    VALUES (?,?,?,?,?,?,?)""",
                 (sid, emp["id"], "2026-03-17", "12:00", "20:00", "07:00", "15:00"))
    conn.commit()
    engine.audit_schedule(conn, sid)
    row = conn.execute("SELECT * FROM violations WHERE schedule_id=? AND type='change_after_posting'", (sid,)).fetchone()
    assert row and row["exposure"] == pytest.approx(75.0)


def test_chicago_change_pays_predictability_hours(conn):
    sid, loc = _sched(conn, "CHI", week="2026-03-16")
    emp = conn.execute("SELECT id, hourly_rate FROM employees WHERE location_id=? LIMIT 1", (loc,)).fetchone()
    conn.execute("""INSERT INTO shifts (schedule_id, employee_id, work_date, start_time, end_time, original_start, original_end)
                    VALUES (?,?,?,?,?,?,?)""",
                 (sid, emp["id"], "2026-03-18", "11:00", "19:00", "07:00", "15:00"))
    conn.commit()
    engine.audit_schedule(conn, sid)
    row = conn.execute("SELECT * FROM violations WHERE schedule_id=? AND type='change_after_posting'", (sid,)).fetchone()
    # one hour of predictability pay, plus Chicago's $300 fine floor per offense
    assert row["exposure"] == pytest.approx(round(8 * 1.0 * emp["hourly_rate"], 2) + 300.0)


def test_clopening_without_consent_is_its_own_violation(conn):
    sid, loc = _sched(conn, "NYC", week="2026-03-23")
    emp = conn.execute("SELECT id FROM employees WHERE location_id=? LIMIT 1", (loc,)).fetchone()
    conn.execute("INSERT INTO shifts (schedule_id, employee_id, work_date, start_time, end_time, consented) VALUES (?,?,?,?,?,0)",
                 (sid, emp["id"], "2026-03-24", "15:00", "23:00"))
    conn.execute("INSERT INTO shifts (schedule_id, employee_id, work_date, start_time, end_time, consented) VALUES (?,?,?,?,?,0)",
                 (sid, emp["id"], "2026-03-25", "06:00", "14:00"))
    conn.commit()
    engine.audit_schedule(conn, sid)
    row = conn.execute("SELECT * FROM violations WHERE schedule_id=? AND type='no_consent_clopening'", (sid,)).fetchone()
    assert row and row["exposure"] == pytest.approx(100.0)


def test_clopening_with_consent_owes_the_premium(conn):
    sid, loc = _sched(conn, "NYC", week="2026-03-30")
    emp = conn.execute("SELECT id FROM employees WHERE location_id=? LIMIT 1", (loc,)).fetchone()
    conn.execute("INSERT INTO shifts (schedule_id, employee_id, work_date, start_time, end_time, consented) VALUES (?,?,?,?,?,1)",
                 (sid, emp["id"], "2026-03-31", "15:00", "23:00"))
    conn.execute("INSERT INTO shifts (schedule_id, employee_id, work_date, start_time, end_time, consented) VALUES (?,?,?,?,?,1)",
                 (sid, emp["id"], "2026-04-01", "07:00", "15:00"))
    conn.commit()
    engine.audit_schedule(conn, sid)
    row = conn.execute("SELECT * FROM violations WHERE schedule_id=? AND type='clopening'", (sid,)).fetchone()
    assert row and row["exposure"] == pytest.approx(100.0)


def test_enough_rest_produces_no_finding(conn):
    sid, loc = _sched(conn, "CHI", week="2026-04-06")
    emp = conn.execute("SELECT id FROM employees WHERE location_id=? LIMIT 1", (loc,)).fetchone()
    conn.execute("INSERT INTO shifts (schedule_id, employee_id, work_date, start_time, end_time) VALUES (?,?,?,?,?)",
                 (sid, emp["id"], "2026-04-07", "07:00", "15:00"))
    conn.execute("INSERT INTO shifts (schedule_id, employee_id, work_date, start_time, end_time) VALUES (?,?,?,?,?)",
                 (sid, emp["id"], "2026-04-08", "07:00", "15:00"))
    conn.commit()
    engine.audit_schedule(conn, sid)
    assert conn.execute("SELECT COUNT(*) c FROM violations WHERE schedule_id=? AND type LIKE '%clopening%'", (sid,)).fetchone()["c"] == 0


def test_summary_totals_match_stored_rows(conn):
    data = engine.summary(conn)
    stored = conn.execute("SELECT ROUND(SUM(exposure),2) e FROM violations").fetchone()["e"]
    assert data["totals"]["exposure"] == pytest.approx(stored)
