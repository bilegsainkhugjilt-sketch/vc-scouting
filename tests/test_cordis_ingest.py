"""Tests for the CORDIS loader, using a tiny fake CORDIS folder (no real downloads needed).

Run: .venv\\Scripts\\python.exe -m pytest
"""
import json
from pathlib import Path

from spinout_scout.db import connect
from spinout_scout.ingest.cordis import build_candidates, build_evidence, load, parse_eur

ORG_HEADER = ("projectID;projectAcronym;organisationID;vatNumber;name;shortName;SME;activityType;street;"
              "postCode;city;country;nutsCode;geolocation;organizationURL;contactForm;contentUpdateDate;rcn;"
              "order;role;ecContribution;netEcContribution;totalCost;endOfParticipation;active")
PROJ_HEADER = ("id;acronym;status;title;startDate;endDate;totalCost;ecMaxContribution;topics;ecSignatureDate;"
               "frameworkProgramme;masterCall;subCall;fundingScheme;nature;objective;contentUpdateDate;rcn;"
               "grantDoi;keywords;Human-validated;legalBasis")
VOC_HEADER = "euroSciVocCode;euroSciVocPath;euroSciVocTitle;euroSciVocDescription;projectID"


def org(pid, oid, name, sme, typ, country, role="participant", ec="100000,50"):
    return f"{pid};X;{oid};;{name};;{sme};{typ};;;City;{country};;;;;;;1;{role};{ec};;;;"


def proj(pid, acronym, start, topics="HORIZON-CL4-2023"):
    return f"{pid};{acronym};SIGNED;Title {acronym};{start};2026-12-31;;;{topics};;HORIZON;{topics};;RIA;;Objective;;;;;;"


def make_fake_cordis(tmp: Path) -> Path:
    for folder in ("horizon", "h2020"):
        (tmp / folder).mkdir(parents=True)
    h = tmp / "horizon"
    (h / "organization.csv").write_text("\n".join([
        ORG_HEADER,
        org("1", "A", "AI Startup GmbH", "true", "PRC", "DE"),     # DACH startup, with German uni
        org("1", "U", "TU Example", "false", "HES", "DE"),
        org("2", "B", "Old Consult GmbH", "true", "PRC", "AT"),    # DACH startup, but old project, no uni
        org("3", "C", "Paris SAS", "true", "PRC", "FR"),           # not DACH
        org("4", "A", "AI Startup GmbH", "true", "PRC", "DE", ec=""),  # EIC Accelerator, no amount
    ]), encoding="utf-8")
    (h / "project.csv").write_text("\n".join([
        PROJ_HEADER,
        proj("1", "SMARTAI", "2023-01-01"),
        proj("2", "OLDP", "2019-05-01"),
        proj("3", "FRP", "2023-01-01"),
        proj("4", "EICX", "2024-01-01", topics="HORIZON-EIC-2024-ACCELERATOR-01"),
    ]), encoding="utf-8")
    (h / "euroSciVoc.csv").write_text("\n".join([
        VOC_HEADER,
        "/1;natural sciences/computer and information sciences/artificial intelligence/machine learning;ml;;1",
    ]), encoding="utf-8")
    for name, header in (("organization.csv", ORG_HEADER), ("project.csv", PROJ_HEADER),
                         ("euroSciVoc.csv", VOC_HEADER)):
        (tmp / "h2020" / name).write_text(header + "\n", encoding="utf-8")
    return tmp


def build(tmp_path):
    conn = connect(tmp_path / "test.db")
    load(conn, make_fake_cordis(tmp_path / "cordis"))
    build_candidates(conn)
    build_evidence(conn, "2026-11-14")
    return conn


def test_parse_eur_handles_decimal_comma_and_blanks():
    assert parse_eur("2073781,25") == 2073781.25
    assert parse_eur("") is None
    assert parse_eur("n/a") is None


def test_only_dach_startup_like_companies_become_candidates(tmp_path):
    conn = build(tmp_path)
    ids = {r[0] for r in conn.execute("SELECT org_id FROM candidates")}
    assert ids == {"A", "B"}  # the French company and the university are not candidates


def test_flags(tmp_path):
    conn = build(tmp_path)
    a = conn.execute("SELECT * FROM candidates WHERE org_id='A'").fetchone()
    b = conn.execute("SELECT * FROM candidates WHERE org_id='B'").fetchone()
    assert (a["university_linked"], a["recent"], a["ai_tagged"], a["eic_accelerator"]) == (1, 1, 1, 1)
    assert (b["university_linked"], b["recent"], b["ai_tagged"], b["eic_accelerator"]) == (0, 0, 0, 0)
    assert a["n_projects"] == 2


def test_every_fact_has_a_tier_and_an_as_of_date(tmp_path):
    conn = build(tmp_path)
    rows = conn.execute("SELECT source_tier, source_type, as_of FROM evidence").fetchall()
    assert rows and all(r["source_tier"] == 1 and r["source_type"] == "cordis_project" for r in rows)
    assert all(r["as_of"] and r["as_of"][:4].isdigit() for r in rows)


def test_conflicting_details_are_logged_not_silently_overwritten(tmp_path):
    folder = make_fake_cordis(tmp_path / "cordis")
    org_file = folder / "horizon" / "organization.csv"
    lines = org_file.read_text(encoding="utf-8").splitlines()
    # company A's second project lists a different city
    lines = [l.replace(";City;DE", ";Munich;DE") if l.startswith("4;") else l for l in lines]
    org_file.write_text("\n".join(lines), encoding="utf-8")
    conn = connect(tmp_path / "t.db")
    load(conn, folder)
    conflict = conn.execute("SELECT * FROM conflicts WHERE org_id = 'A' AND field = 'city'").fetchone()
    assert conflict is not None
    assert {"City", "Munich"} == {a["value"] for a in json.loads(conflict["alternatives"])}


def test_every_evidence_row_has_a_cordis_link(tmp_path):
    conn = build(tmp_path)
    rows = conn.execute("SELECT * FROM evidence").fetchall()
    assert rows, "expected some evidence"
    assert all(r["source_url"].startswith("https://cordis.europa.eu/project/id/") for r in rows)
    types = {r["claim_type"] for r in rows if r["org_id"] == "A"}
    assert types == {"eu_grant", "eic_accelerator", "university_partner"}
