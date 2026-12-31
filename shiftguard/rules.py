"""Jurisdiction rules, each with the source it was read from.

Premium amounts are modelled as the statutory maximum where the exact tier
depends on how much notice the employer gave. The audit therefore reports
exposure as an upper bound and says so, rather than pretending to a precision
the statute does not give without the hours-of-notice calculation.
"""
from __future__ import annotations

JURISDICTIONS = {
    "NYC": {
        "name": "New York City — Fair Workweek (fast food)",
        "notice_days": 14,
        "change_premium_max": 75.0,
        "change_premium_min": 10.0,
        "min_rest_hours": 11,
        "clopening_premium": 100.0,
        "clopening_needs_consent": True,
        "fine_per_offense": 0.0,
        "fine_note": "DCWP enforcement actions settle for restitution plus penalties; no fixed per-offense schedule in the FAQ.",
        "source": "https://www.nyc.gov/assets/dca/downloads/pdf/workers/FAQs-FairWorkweek-FastFood.pdf",
        "source_note": "DCWP Fair Workweek FAQ: 14 days' notice; $10-$75 schedule change premium; no clopening with less than 11 hours between shifts without permission, $100 premium if consented and worked.",
    },
    "CHI": {
        "name": "Chicago — Fair Workweek Ordinance",
        "notice_days": 14,
        "change_premium_max": None,  # one hour of predictability pay, computed per shift
        "predictability_hours": 1.0,
        "min_rest_hours": 10,
        "clopening_premium": None,   # 1.25x pay for the affected shift
        "clopening_multiplier": 1.25,
        "fine_per_offense": 300.0,
        "fine_note": "Fines run $300-$500 per offense, counted per employee and per day; exposure uses the $300 floor.",
        "coverage_note": "Covers employers with 100+ employees worldwide (restaurants: 30 locations and 250 employees) and employees earning up to $33.85/hour as of 1 July 2026.",
        "source": "https://www.shiftamp.com/blog/fair-workweek-chicago",
        "source_note": "Code figures checked 12 October 2026 against the Municipal Code of Chicago: 14 days' notice, one hour predictability pay for most late changes, 1.25x pay for a shift starting under 10 hours after the last, $300-$500 fines per offense.",
    },
}

VIOLATION_TYPES = {
    "late_posting": "Schedule posted with less notice than the law requires",
    "change_after_posting": "Shift changed after the schedule was posted",
    "clopening": "Less than the required rest between shifts",
    "no_consent_clopening": "Clopening scheduled without the employee's written consent",
}
