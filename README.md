# Agency Budget Management Tool

A shareable interactive budget pacing app for paid media teams.

## Features
- Editable campaign pacing grid (100+ campaigns supported).
- Auto-calculations for:
  - Roll/Remove
  - Total Adjusted Budget
  - Remaining Budget
  - Daily Spend Target (monthly budgets only)
- Lifetime/flighted budget logic: daily spend target is disabled.
- Dashboard KPIs: total adjusted budget, MTD spend, risk counts, paced count.
- Risk alerts table (at risk / overspend / underspend).
- Role-style filters for CSM and Owner.
- CSV upload + downloadable monthly snapshot.
- Natural-language query prototype for quick risk lookups.

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Required input columns (CSV)
- Campaign ID
- Client
- Campaign
- Platform
- Tactic
- CSM
- Owner
- Start
- End
- Budget Mode (`monthly` or `lifetime_flighted`)
- Budgeted Ad Spend
- Previous ADJ Month
- Previous Month Actual
- MTD Spend
- Paced

## Calculation rules
- `Roll • Remove = Previous ADJ Month - Previous Month Actual`
- `Total Adj Spend = Budgeted Ad Spend + Roll • Remove`
- `Remaining Budget = Total Adj Spend - MTD Spend`
- For monthly budgets only:
  - `Daily Spend = Remaining Budget / Remaining Active Days`
- Pacing Status:
  - On Track: within ±5%
  - At Risk: ±5% to ±10%
  - Overspend Risk: > +10%
  - Underspend Risk: < -10%

## Notes
- Currency arithmetic uses decimal rounding to 2 places.
- All computed values refresh when inputs change.
- This version is an MVP intended for team sharing and rapid iteration.
