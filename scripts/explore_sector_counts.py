"""Week-1 exploration (2026-11-14): how many DACH startup-like companies does CORDIS hold, per candidate sector?

"Startup-like" = SME flag true AND activityType PRC (private for-profit).
Usage: python scripts/explore_sector_counts.py data/raw/cordis

"University-linked" = in at least one project together with a higher-education (HES)
participant from the same country.
"""
import csv
import sys
from collections import defaultdict

csv.field_size_limit(10**9)
sys.stdout.reconfigure(encoding="utf-8")  # company names contain ü, ö, é; the Windows console defaults to cp1251
BASE = sys.argv[1]
DACH = {"DE", "AT", "CH"}

SECTORS = {
    # Chosen demo focus (DECISIONS D16): AI as the core technology, any vertical.
    "AI as core tech (any vertical)": ["artificial intelligence", "machine learning", "neural network",
                                       "computer vision", "natural language processing", "deep learning",
                                       "data science"],
    "Robotics / automation only": ["robot", "automation"],
    "Industrial AI / robotics": ["artificial intelligence", "machine learning", "robot", "computer vision",
                                 "automation", "neural network"],
    "Climate / energy hardware": ["renewable energy", "energy storage", "batter", "hydrogen", "fuel cell",
                                  "solar", "wind power", "wind energy", "carbon capture", "electrolys", "heat pump"],
    "Medtech / health devices": ["medical engineering", "biomedical engineering", "medical device", "diagnos",
                                 "medical imaging", "prosthe", "implant"],
    "Semiconductors / quantum / photonics": ["quantum", "semiconductor", "microelectronic", "photonic",
                                             "laser", "integrated circuit"],
}


def rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f, delimiter=";")


projects = {}      # projectID -> dict(start, scheme, topics, programme)
proj_orgs = defaultdict(list)  # projectID -> [(orgID, country, sme, type)]
org_names = {}
proj_sectors = defaultdict(set)

for prog in ("horizon", "h2020"):
    for r in rows(f"{BASE}/{prog}/project.csv"):
        projects[r["id"]] = {"start": r["startDate"], "scheme": r["fundingScheme"], "topics": r["topics"],
                             "call": r["masterCall"], "prog": prog}
    for r in rows(f"{BASE}/{prog}/organization.csv"):
        proj_orgs[r["projectID"]].append((r["organisationID"], r["country"], r["SME"], r["activityType"]))
        org_names[r["organisationID"]] = r["name"]
    for r in rows(f"{BASE}/{prog}/euroSciVoc.csv"):
        path = r["euroSciVocPath"].lower()
        for sector, kws in SECTORS.items():
            if any(k in path for k in kws):
                proj_sectors[r["projectID"]].add(sector)

startup_orgs = set()
linked_orgs = set()
recent_orgs = set()          # in a project starting 2021 or later
eic_orgs = defaultdict(set)  # kind -> orgs
org_sectors = defaultdict(set)

for pid, orgs in proj_orgs.items():
    p = projects.get(pid, {})
    hes_countries = {c for (_, c, _, t) in orgs if t == "HES"}
    is_eic = "EIC" in (p.get("call", "") + p.get("topics", "") + p.get("scheme", ""))
    eic_kind = None
    if is_eic:
        t = (p.get("topics", "") + p.get("call", "")).upper()
        eic_kind = ("Accelerator" if "ACCELERATOR" in t else "Pathfinder" if "PATHFINDER" in t
                    else "Transition" if "TRANSITION" in t else "Other EIC")
    for oid, c, sme, t in orgs:
        if c in DACH and sme == "true" and t == "PRC":
            startup_orgs.add(oid)
            if c in hes_countries:
                linked_orgs.add(oid)
            if p.get("start", "") >= "2021":
                recent_orgs.add(oid)
            if eic_kind:
                eic_orgs[eic_kind].add(oid)
            org_sectors[oid] |= proj_sectors.get(pid, set())

core = linked_orgs & recent_orgs
print(f"DACH SME for-profit organisations in CORDIS (H2020 + Horizon Europe): {len(startup_orgs)}")
print(f"  ...with a same-country university project partner:                 {len(linked_orgs)}")
print(f"  ...active in a project starting 2021+:                             {len(recent_orgs)}")
print(f"  ...both (university-linked AND recent) = candidate pool:           {len(core)}")
print("EIC participation (DACH SMEs):", {k: len(v) for k, v in eic_orgs.items()})
print()
print(f"{'Sector':40} {'pool':>6} {'all SMEs':>9} {'EIC Accel.':>11}")
for s in SECTORS:
    pool = sum(1 for o in core if s in org_sectors[o])
    alls = sum(1 for o in startup_orgs if s in org_sectors[o])
    eic = sum(1 for o in eic_orgs.get("Accelerator", set()) if s in org_sectors[o])
    print(f"{s:40} {pool:>6} {alls:>9} {eic:>11}")

import random
random.seed(7)
sample = sorted(o for o in core if "AI as core tech (any vertical)" in org_sectors[o])
print("\nRandom sample, AI-as-core-tech pool:")
for o in random.sample(sample, 15):
    print("  -", org_names[o])
