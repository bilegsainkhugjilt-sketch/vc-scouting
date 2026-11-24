"""scoured. (package name kept as spinout_scout): thesis -> explained shortlist -> cited first-screen memo.

Pipeline (one subpackage per step):
    ingest   -> load seed lists (Deep Tech Finder, CORDIS, EIC) into SQLite      (week 2)
    enrich   -> attach grants, patents, website facts as evidence rows            (week 3)
    scoring  -> thesis -> criteria -> per-criterion judgements -> weighted score (week 4)
    memo     -> cited one-page memo + check that every fact cites evidence       (week 5)
"""
