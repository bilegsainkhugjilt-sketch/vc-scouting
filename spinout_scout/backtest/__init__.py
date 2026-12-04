"""Backtest-lite (docs/backtest-and-quality-plan.md Part 1, DECISIONS D57-D58).

Question: if an analyst had used the tool's sourcing rule on date T, would its top-ranked companies have
announced an equity funding round in the next 18 months more often than chance or simple rules?

Separation, enforced by code layout and a test:
- `universe` and `score` read ONLY the working database, and only facts dated on or before T.
- `labels` writes outcomes into a separate file, backtest/outcomes.db, which `universe` and `score` never open.
- `evaluate` is the only module that joins rankings and outcomes.
"""
