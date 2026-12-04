"""The ranking under test and its baselines (plan 1.7). Fixed on 2026-12-04, BEFORE any outcome label exists
(DECISIONS D58). Changing it after seeing labels would invalidate the backtest: bump SCORE_VERSION and say so.

The rule encodes the tool's thesis, "young, research-backed companies building their own AI product":
    +3    first EU project at most 3 years before the cutoff (young)       (+1.5 if at most 5 years)
    +2    an innovation grant for its own product (SME Instrument or EIC)
    +1    an EU project together with a university
    +1    coordinated an AI project (leads, not just joins)
    +0-1  number of AI projects, capped at 3
    -2    more than 10 EU projects (looks like an established R&D service firm)
Ties: larger EU funding first, then org_id.
"""
import numpy as np
import pandas as pd

SCORE_VERSION = 1
SEED = 2026


def tool_score(f: pd.DataFrame) -> pd.Series:
    young = np.where(f["years_active"] <= 3, 3.0, np.where(f["years_active"] <= 5, 1.5, 0.0))
    return (young + 2 * f["innov"] + 1 * f["uni_partner"] + 1 * f["coord_ai"]
            + f["n_ai"].clip(upper=3) / 3 - 2 * (f["n_projects"] > 10)).astype(float)


def rank_tool(f: pd.DataFrame) -> list[str]:
    s = f.assign(score=tool_score(f))
    return s.sort_values(["score", "ec_total", "org_id"], ascending=[False, False, True])["org_id"].tolist()


def rank_heuristic(f: pd.DataFrame, seed: int = SEED) -> list[str]:
    """Plan baseline: 'EIC Accelerator winner or university-linked' first, random order within each group."""
    rnd = np.random.default_rng(seed).permutation(len(f))
    s = f.assign(flag=(f["eic_acc"] | f["uni_partner"]).astype(int), rnd=rnd)
    return s.sort_values(["flag", "rnd"], ascending=[False, True])["org_id"].tolist()


def rank_recency(f: pd.DataFrame) -> list[str]:
    """Plan baseline: newest first EU project first."""
    return f.sort_values(["first_date", "org_id"], ascending=[False, True])["org_id"].tolist()


def random_sample(f: pd.DataFrame, n: int, seed: int = SEED) -> list[str]:
    """For the base rate: a fixed random sample of the universe."""
    ids = sorted(f["org_id"])
    return list(np.random.default_rng(seed).choice(ids, size=min(n, len(ids)), replace=False))


RANKINGS = {"tool": rank_tool, "heuristic": rank_heuristic, "recency": rank_recency}
