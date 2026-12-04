"""Point-in-time universe and features from CORDIS (plan 1.3-1.4).

Universe at cutoff T: every private for-profit SME in Germany, Austria or Switzerland that took part in an
AI-tagged EU project signed on or before T, including companies that later closed or never raised (no
survivorship bias). Features use only projects dated on or before T; `features` asserts it.
Date of a project = its signature date, or its start date when CORDIS has no signature date.
"""
import datetime as dt

import pandas as pd

DACH = ("DE", "AT", "CH")
INNOVATION_SCHEMES = ("SME%", "%EIC%")  # SME Instrument and EIC: grants for a company's own product


def _date(col: str = "p") -> str:
    return f"COALESCE(NULLIF({col}.signature_date, ''), {col}.start_date)"


def universe(conn, cutoff: str) -> list[str]:
    rows = conn.execute(f"""
        SELECT DISTINCT o.org_id FROM organisations o JOIN participations pa USING (org_id)
        JOIN projects p USING (project_id)
        WHERE o.country IN {DACH} AND o.is_sme = 1 AND o.activity_type = 'PRC'
          AND p.is_ai = 1 AND {_date()} <= ?
          AND o.org_id NOT LIKE '%:%'  -- university-register companies have no point-in-time record
        ORDER BY o.org_id""", (cutoff,)).fetchall()
    return [r[0] for r in rows]


def features(conn, cutoff: str) -> pd.DataFrame:
    """One row per universe company, built only from projects dated on or before the cutoff."""
    ids = universe(conn, cutoff)
    rows = pd.read_sql_query(f"""
        SELECT pa.org_id, pa.role, pa.ec_contribution, p.project_id, p.is_ai, p.is_eic_accelerator,
               p.funding_scheme, {_date()} AS d,
               EXISTS (SELECT 1 FROM participations q JOIN organisations u USING (org_id)
                       WHERE q.project_id = p.project_id AND u.activity_type = 'HES') AS with_uni
        FROM participations pa JOIN projects p USING (project_id)
        WHERE pa.org_id IN (SELECT DISTINCT o.org_id FROM organisations o JOIN participations x USING (org_id)
                            JOIN projects y USING (project_id)
                            WHERE o.country IN {DACH} AND o.is_sme = 1 AND o.activity_type = 'PRC'
                              AND y.is_ai = 1 AND {_date('y')} <= ?)
          AND {_date()} <= ?""", conn, params=(cutoff, cutoff))
    assert (rows["d"] <= cutoff).all(), "a record dated after the cutoff reached the features"
    innov = rows["funding_scheme"].fillna("").str.contains("SME|EIC", regex=True)
    rows = rows.assign(innov=innov, coord_ai=(rows["role"] == "coordinator") & (rows["is_ai"] == 1))
    g = rows.groupby("org_id")
    t = dt.date.fromisoformat(cutoff)
    f = pd.DataFrame({
        "first_date": g["d"].min(),
        "n_projects": g["project_id"].nunique(),
        "n_ai": rows[rows["is_ai"] == 1].groupby("org_id")["project_id"].nunique(),
        "uni_partner": g["with_uni"].max().astype(bool),
        "innov": g["innov"].max(),
        "eic_acc": g["is_eic_accelerator"].max().astype(bool),
        "coord_ai": g["coord_ai"].max(),
        "ec_total": g["ec_contribution"].sum(min_count=1).fillna(0.0),
    }).reindex(ids)
    f["n_ai"] = f["n_ai"].fillna(0).astype(int)
    f["years_active"] = [(t - dt.date.fromisoformat(d[:10])).days / 365.25 for d in f["first_date"]]
    f["cutoff"] = cutoff
    return f.reset_index(names="org_id")
