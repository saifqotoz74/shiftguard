# Shiftguard

**Predictive-scheduling compliance, audited schedule by schedule.**

Fair Workweek laws now cover fast food and retail in New York City, Chicago, Seattle, Philadelphia, San Francisco, Los Angeles and more. They require schedules posted weeks in advance, premium pay for late changes, minimum rest between shifts, and consent before a clopening. Operators run this on paper, a spreadsheet and a manager's memory — and the enforcement is real: NYC's consumer protection agency announced settlements of about **$1.8 million** with two employers in March 2026 for Fair Workweek violations.

Shiftguard takes the schedule export, applies the jurisdiction's rules, and returns every finding with the premium or fine it exposes the operator to — plus a compliance report per location and week.

![Exposure](docs/screenshots/overview.png)

## The evidence this is built on

**Documented, recurring pain with public enforcement:**
- NYC DCWP enforcement: settlements of more than $1.8 million in restitution with two employers announced in March 2026, with continued Fair Workweek actions against fast food and retail employers (Kaufman Dolowich, October 2026). https://www.kaufmandolowich.com/news-resources/nyc-fair-workweek-enforcement-puts-employers-on-notice-by-aaron-solomon-esq-and-ted-hillebrand-esq-10-1-2026/
- Fox Rothschild, June 2026: NYC fast food and retail employers pay nearly $2 million to settle Fair Workweek violations. https://www.foxrothschild.com/publications/nyc-fast-food-and-retail-employers-pay-nearly-2-million-to-settle-fair-workweek-violations
- Ruth's Chris paid the largest penalty to date under Philadelphia's Fair Workweek law (2022). https://www.reddit.com/r/antiwork/comments/z2ekkn/ruths_chris_steak_house_pays_largest_penalty_to/
- Littler, February 2026: the state and local requirements vary enough that multi-site operators cannot apply one schedule policy. https://www.littler.com/news-analysis/asap/untangling-varying-requirements-state-and-local-fair-workweek-laws
- Restaurant Business reporting a study finding 4 out of 5 establishments in covered areas saw labor costs rise after scheduling laws took effect. https://www.restaurantbusinessonline.com/workforce/scheduling-laws-drop-new-cost-restaurants-study-finds

**Money is already being spent in this workflow:** operators pay per location per month for scheduling software — 7shifts and Homebase publish per-location plans, and the 2026 pricing comparisons put restaurant scheduling at a monthly per-location fee (https://www.7shifts.com/pricing/, https://kronto.com/guides/restaurant-scheduling-software-pricing). That is the budget line, and none of those tools audits the schedule against the statute.

**The recurrence is structural:** a schedule is posted every week, per location, forever. Every late change and every clopening is a fresh exposure.

## What it does

1. **Models the jurisdiction**: notice days, change premium, minimum rest, clopening premium, fine per offense, and the source document each number came from (NYC and Chicago configured).
2. **Imports the schedule**: location, week, posting timestamp, employee, shift, and — where the operator has it — the originally posted start/end and whether the employee consented.
3. **Audits** four rules:
   - the schedule was posted inside the notice period (`late_posting`);
   - a shift changed after posting (`change_after_posting`), priced at NYC's $75 statutory maximum or Chicago's one hour of predictability pay at the employee's rate;
   - less than the required rest between shifts (`clopening`), priced at NYC's $100 premium or Chicago's 1.25× on the affected shift;
   - a clopening with no recorded consent (`no_consent_clopening`), which is a violation whether or not the premium is paid.
4. **Adds the fine floor** where the jurisdiction sets one (Chicago: $300 per offense, counted per employee per day) so the exposure number is not just the premium.
5. **Produces a compliance report per location and week**, with the rule source quoted.

![Findings](docs/screenshots/violations.png)

## Run it

```bash
pip install -r requirements.txt
python3 -m shiftguard seed     # 2 locations, 4 weeks each, with planted violations
python3 -m shiftguard serve    # http://127.0.0.1:8000
```

`python3 -m shiftguard audit` prints the totals by rule. Tests: `python3 -m pytest -q` — 10 tests covering notice periods, NYC and Chicago change pricing, consented and unconsented clopenings, sufficient rest, and the API.

## What actually works

- The four rules are computed from real dates and times, and the two jurisdictions price the same violation differently — which is the point of the product.
- On the demo (8 schedules, 2 cities, 4 weeks) it finds 36 findings and about **$6,337** of exposure: $4,567 from changes after posting, $1,770 from clopenings, $300 of unconsented-clopening exposure.
- The report quotes the source document and the notice date, so a manager can check the finding against the law.
- Exposure totals reconcile to the stored rows (there is a test for exactly that).

## What does not work, and the honest limits

- **Two jurisdictions only.** NYC fast food and Chicago. Seattle, Philadelphia, San Francisco, LA, Berkeley, Emeryville and Oregon all have their own versions, and none are encoded.
- **NYC change premiums are modelled at the statutory maximum ($75).** The law scales the premium ($10–$75) with how much notice the employer gave; the tier calculation is not implemented, so exposure is an upper bound. Chicago's predictability pay is computed exactly.
- **Coverage tests are not applied.** Chicago only reaches employers above a headcount and wage threshold, and NYC only fast food employees; the tool audits whatever schedule you give it and does not decide whether the law applies.
- **Consent is a flag on the shift**, not a signed record. The real control is a written consent trail, which this does not store.
- **Demo data is synthetic**, with violations planted.

## Who pays, and what for

- **Buyer:** the multi-unit operator — a fast food franchisee or restaurant group with locations in two or more covered jurisdictions, where one policy cannot satisfy every city. Second buyer: the employment lawyer or HR consultant who audits clients' schedules after a complaint.
- **What they pay today:** per-location scheduling software (7shifts/Homebase tier), plus settlements and penalties when it goes wrong ($1.8M in one NYC announcement).
- **Price:** per location per month, positioned as an add-on to the scheduling tool they already pay for, with a per-audit option for consultants.
- **Why it can win:** the scheduling vendors sell the schedule, not the compliance check; the legal answer lives in a memo nobody re-reads. A per-city rule set with an audit trail is the missing layer, and the enforcement numbers make the sale.

## Why now

Enforcement moved from guidance to money: NYC's 2026 settlements, Philadelphia's penalties, and a growing patchwork as more cities adopt the model. At the same time operators are already exporting schedules from software, so the data needed for an audit exists without new work.

## The hardest part

Keeping the rule set correct across cities that differ in small, expensive ways — notice days, what counts as a change, who is covered, whether the premium is per change or per hour — and proving the finding from the operator's own records. A false "you're compliant" is the failure that matters, which is why the tool reports exposure as an upper bound rather than pretending to precision.

## What I would build next

1. The remaining jurisdictions, each with its source, starting with Seattle, Philadelphia and San Francisco.
2. Coverage determination: headcount, wage threshold and employee classification per city, so the tool says whether the law applies before it audits.
3. Consent and change-log capture: a signed consent record and an immutable schedule-change log, which is what a regulator asks for.
4. Time-clock integration, so the audit uses what was actually worked rather than what was scheduled.
5. Retroactive audit: past schedules, to quantify exposure before a complaint arrives.

## Layout

```
shiftguard/
  rules.py     jurisdiction rules with sources
  engine.py    notice, change and rest audit, exposure calculation
  seed.py      demo schedules with planted violations
  api.py       FastAPI app and routes
  web/         single-page UI (no build step)
tests/         10 tests across rules, pricing and API
```

## Licence

MIT. Demo data is synthetic.
