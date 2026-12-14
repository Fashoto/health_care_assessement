"""Build data.js for the Lagos AYP scorecard dashboard.

Reads the YAH scorecard workbook (sheets DOM 1 .. DOM 6) and the national LGA
boundary SQLite, keeps Lagos State only, and writes ../data.js
(window.SCORECARD = {...}).

Usage:
    python3 scripts/build_data.py [workbook.xlsx] [lga_boundaries.sqlite]
"""
import json
import re
import sys
from pathlib import Path

import geopandas as gpd
import openpyxl

ROOT = Path(__file__).resolve().parent.parent
XLSX = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "/Users/BusayoFashoto/Desktop/repo/YAH SCORECARD INDICATORS (1) (1).xlsx")
GPKG = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(
    "/Users/BusayoFashoto/Desktop/4_april_26/4th_april_2026/boundary_data/lga_15042026.sqlite")
# Indicator list for the thematic-area scorecard page (S/N, DOMAIN, INDICATOR, NUMERATOR, DENOMINATOR).
SC_XLSX = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(
    "/Users/BusayoFashoto/Desktop/repo/YAH SCORECARD INDICATORS.xlsx")

# Rating rules, one per indicator row in sheet order.
#   ("higher", good, fair): >= good is Good, >= fair is Fair, otherwise Poor
#   ("lower",  good, fair): <  good is Good, <= fair is Fair, otherwise Poor
#   ("context",)          : reported but not rated (no direction or target set)
# `band` is the text shown to readers; `basis` says where the band came from.
DOM1_BAND = ("higher", 80, 50)
DEFAULT = ("higher", 80, 50)
RULES = {
    "DOM 1": [
        (DOM1_BAND, "<50% · 50–79% · ≥80%", "sheet"),
        (DOM1_BAND, "<50% · 50–79% · ≥80%", "sheet"),
        (DOM1_BAND, "<50% · 50–79% · ≥80%", "sheet"),
        (("lower", 5, 15), "<5% · 5–15% · >15%", "sheet"),
        (("higher", 95, 70), "≥95% · 70–95% · <70%", "sheet"),
        (("context",), "Reference: <10% · 10–15%", "sheet"),
        (("higher", 95, 70), "≥95% · 70–95% · <70%", "sheet"),
        (("lower", 5, 15), "<5% · 5–15% · >15%", "sheet"),
        (("lower", 5, 15), "<5% · 5–15% · >15%", "sheet"),
        (("lower", 5, 15), "<5% · 5–15% · >15%", "assumed"),
    ],
    "DOM 2": [
        (DEFAULT, "<50% · 50–79% · ≥80%", "default"),
        (DEFAULT, "<50% · 50–79% · ≥80%", "default"),
        (("context",), "No target set", "none"),
        (("higher", 75, 50), ">75% · 50–75% · <50%", "sheet"),
    ],
    "DOM 3": [(("higher", 75, 50), ">75% · 50–75% · <50%", "sheet")] * 7
    + [(("lower", 5, 15), "<5% · 5–15% · >15%", "sheet"),
       (("higher", 75, 50), ">75% · 50–75% · <50%", "sheet")],
    "DOM 4": [
        (("higher", 70, 31), "<30% · 31–69% · 70–100%", "sheet"),
        (("higher", 70, 31), "<30% · 31–69% · 70–100%", "assumed"),
    ],
    "DOM 5": [(DEFAULT, "<50% · 50–79% · ≥80%", "default")] * 4
    + [(("context",), "No target set", "none"),
       (DEFAULT, "<50% · 50–79% · ≥80%", "default")],
    "DOM 6": [(("higher", 80, 60), "20–50% · 60–70% · 80–100%", "sheet")],
}

DOMAINS = [
    ("DOM 1", "d1", "Health outcomes and conditions", "heart"),
    ("DOM 2", "d2", "Health behaviours and risks", "activity"),
    ("DOM 3", "d3", "Systems performance and interventions", "building"),
    ("DOM 4", "d4", "Socio-cultural, economic, educational and environmental determinants", "book"),
    ("DOM 5", "d5", "Policies, programmes and laws", "scale"),
    ("DOM 6", "d6", "Subjective well-being", "smile"),
]

# Readable labels; the sheet wording is kept as `sheetName`.
SHORT = {
    "d1-1": "AYP (10–24) reached with SRH information",
    "d1-2": "AYP (10–24) reached with SRH services",
    "d1-3": "HPV vaccination coverage, girls 9–14",
    "d1-4": "HIV positivity rate, adolescents",
    "d1-5": "ART initiation rate, adolescents",
    "d1-6": "Share of ART clients aged 10–24 (TX_CURR)",
    "d1-7": "Viral suppression, adolescents & young people",
    "d1-8": "HBV positivity rate, adolescents",
    "d1-9": "HCV positivity rate, adolescents",
    "d1-10": "TB positivity rate, adolescents",
    "d2-1": "Males 10–24 receiving contraception",
    "d2-2": "Females 10–24 using modern contraception",
    "d2-3": "Adolescents (10–19) among all deliveries",
    "d2-4": "Schools reached with menstrual hygiene education",
    "d3-1": "AYP (10–24) receiving 4 ANC visits",
    "d3-2": "Young mothers receiving PNC within 72 hrs",
    "d3-3": "Sexual violence cases that are AYP (10–24)",
    "d3-4": "Domestic violence cases that are AYP (10–24)",
    "d3-5": "State facilities with YFS-trained providers",
    "d3-6": "State facilities accessible to AYP living with disability",
    "d3-7": "State facilities with youth-friendly corners",
    "d3-8": "AYP pregnancy-related mortality",
    "d3-9": "LGAs/LCDAs with functioning youth-friendly centres",
    "d4-1": "Schools offering Family Life Health Education",
    "d4-2": "AYP who completed primary & secondary school",
    "d5-1": "National adolescent health policies domesticated",
    "d5-2": "State TWG meetings on adolescent & youth health held",
    "d5-3": "LGAs that commemorated IAHW",
    "d5-4": "Pregnant teenagers (10–19) enrolled in LASHMA BHCPF",
    "d5-5": "Share of health allocation going to AYP",
    "d5-6": "AYP annual operational plan implementation rate",
    "d6-1": "AYP with someone to talk to about problems",
}

# Column positions (0-based) of source and comment per sheet.
SRC_COL = {"DOM 1": 11, "DOM 2": 11, "DOM 3": 11, "DOM 4": 8, "DOM 5": 8, "DOM 6": None}
COM_COL = {"DOM 1": 12, "DOM 2": 12, "DOM 3": 12, "DOM 4": 12, "DOM 5": None, "DOM 6": None}


def clean(v):
    if v is None:
        return None
    if isinstance(v, str):
        v = re.sub(r"\s+", " ", v).strip()
        return v or None
    return v


def num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def rate(rule, pct):
    kind = rule[0]
    if kind == "context":
        return "context"
    good, fair = rule[1], rule[2]
    if kind == "higher":
        return "good" if pct >= good else "fair" if pct >= fair else "poor"
    return "good" if pct < good else "fair" if pct <= fair else "poor"


def read_indicators(wb):
    out = []
    for sheet, did, dname, _ in DOMAINS:
        ws = wb[sheet]
        rows = [list(r) for r in ws.iter_rows(min_row=2, values_only=True)]
        found = []
        for i, r in enumerate(rows):
            ind = clean(r[2]) if len(r) > 2 else None
            if not ind:
                if found:
                    break
                continue
            numv, denv = r[4], r[6]
            # DOM 6 keeps its figures on the following row.
            if sheet == "DOM 6" and numv is None and i + 1 < len(rows):
                numv, denv = rows[i + 1][4], rows[i + 1][6]
            found.append((r, numv, denv))
        rules = RULES[sheet]
        assert len(rules) == len(found), (sheet, len(rules), len(found))
        for k, ((r, numv, denv), (rule, band, basis)) in enumerate(zip(found, rules)):
            n, d = num(numv), num(denv)
            note = None
            if n is None or d is None or d == 0:
                status, pct = "nodata", None
                if n is None and d is None:
                    note = "Numerator and denominator not reported."
                elif n is None:
                    note = "Numerator not reported."
                elif d is None:
                    note = f"Denominator not numeric (recorded as “{clean(denv)}”)." if denv else "Denominator not reported."
                else:
                    note = "Denominator is zero."
            else:
                pct = n / d * 100
                status = rate(rule, pct)
                if pct > 100:
                    status = "check"
                    note = "Above 100%: numerator and denominator are not on the same population."
            src = clean(r[SRC_COL[sheet]]) if SRC_COL[sheet] is not None and len(r) > SRC_COL[sheet] else None
            com = clean(r[COM_COL[sheet]]) if COM_COL[sheet] is not None and len(r) > COM_COL[sheet] else None
            if src and src.strip() == "":
                src = None
            if sheet == "DOM 5" and src == "No Evidence":
                com, src = "No evidence provided.", None
            out.append({
                "id": f"{did}-{k + 1}",
                "domain": did,
                "name": SHORT.get(f"{did}-{k + 1}", clean(r[2])),
                "sheetName": clean(r[2]),
                "numLabel": clean(r[3]),
                "num": n,
                "denLabel": clean(r[5]),
                "den": d,
                "pct": pct,
                "status": status,
                "rule": list(rule),
                "band": band,
                "basis": basis,
                "source": src,
                "comment": com,
                "note": note,
            })
    return out


def read_hpv(wb):
    ws = wb["DOM 1"]
    hdr = None
    rows = []
    for r in ws.iter_rows(values_only=True):
        if r[1] == "LGA":
            hdr = True
            continue
        if hdr:
            name = clean(r[1])
            if not name or name.upper() == "LAGOS STATE":
                break
            rows.append({
                "lga": name,
                "fixed9": r[2] or 0, "out9": r[3] or 0,
                "out1014": r[4] or 0, "fixed1014": r[5] or 0,
                "total": r[6] or 0,
            })
    return rows


# ---- Placeholder records (flagged `dummy` in data.js, shown as "No Data") ----
# Indicators the workbook leaves blank. They are recorded as 0 (numerator,
# denominator and value) with status "nodata" until real figures arrive.
DUMMY_STATE = {"d1-10", "d3-2", "d3-4", "d4-2", "d5-1", "d5-3", "d5-4"}
# State-level only: policy, budget and planning measures have no LGA split.
NO_LGA = {"d3-5", "d3-6", "d3-7", "d3-9", "d5-1", "d5-2", "d5-3", "d5-5", "d5-6"}


def add_dummy(indicators, hpv):
    keys = [h["key"] for h in hpv]
    for i in indicators:
        i["dummy"] = False
        if i["status"] == "nodata" and i["id"] in DUMMY_STATE:
            i.update(num=0, den=0, pct=0, dummy=True, status="nodata",
                     note=(i["note"] + " " if i["note"] else "") + "No data yet: recorded as 0.")
        i["lga"] = None
        if i["id"] in NO_LGA or i["pct"] is None or i["status"] == "check":
            continue
        # LGA splits have no real figures (only HPV doses do): recorded as 0.
        rows = {}
        for k in keys:
            n = next(h["total"] for h in hpv if h["key"] == k) if i["id"] == "d1-3" else 0
            rows[k] = {"num": n, "den": 0, "pct": 0, "status": "nodata"}
        i["lga"] = rows


# Scorecard rows in workbook order -> the dashboard indicator(s) that supply the value.
# Several ids are summed (numerators and denominators). An empty list means no figure yet;
# its rule then comes from the second item.
SC_MATCH = [
    ["d1-1"], ["d1-2"],                                   # SRH information / services
    ["d2-1"], ["d2-2"], ([], "higher"),                   # contraception male / female; SBA deliveries
    ["d3-1"], ([], "context"), ["d2-3"], ["d3-2"],        # 4 ANC; deliveries 10-24; deliveries 10-19; PNC
    ["d3-3"], ["d3-4"], ["d3-5"], ["d3-6"], ["d3-7"],     # SV; DV; YFS trained; LWD access; YF corners
    ["d3-8"], ["d3-9"],                                   # pregnancy mortality; LGAs with YFCs
    ["d1-3"], ["d1-4"], ["d1-5"], ["d1-8", "d1-9"],       # HPV; HIV; ART; HBV/HCV (summed)
    ["d1-10"],                                            # TB
    ["d5-1"], ["d5-2"], ["d5-3"], ["d5-4"], ["d5-5"], ["d5-6"],
    ["d6-1"],
]


def read_scorecard():
    if not SC_XLSX.exists():
        print(f"Scorecard workbook not found ({SC_XLSX}); the Scorecard page is left out.")
        return None
    ws = openpyxl.load_workbook(SC_XLSX, data_only=True).worksheets[0]
    # Domains by name (column B, carried down until the next S/N). The workbook lists
    # "Health Outcomes and Condition" twice (S/N 1 and 4); both sections form one domain.
    # Domains are numbered 1, 2, ... in the order they first appear.
    rows, area, group, nums = [], None, None, {}
    for r in ws.iter_rows(min_row=2, values_only=True):
        name = clean(r[3]) if len(r) > 3 else None
        if r[0] is not None:
            area = clean(r[1])
            group = nums.setdefault(area.lower(), len(nums) + 1)
        if not name:
            continue
        rows.append({"group": group, "area": area, "name": name, "numLabel": clean(r[4]), "denLabel": clean(r[5])})
    assert len(rows) == len(SC_MATCH), (len(rows), len(SC_MATCH))
    for row, m in zip(rows, SC_MATCH):
        ids, rule = (m if isinstance(m, tuple) else (m, None))
        row["ids"] = ids
        if rule:
            row["rule"] = rule
    return {"title": "Lagos State adolescent & young people health indicators by thematic area",
            "file": SC_XLSX.name, "rows": rows}


def key(s):
    return re.sub(r"[^a-z]", "", s.lower())


def read_geo(hpv):
    g = gpd.read_file(GPKG, layer="lga_15042026")
    g = g[g["statecode"] == "LA"].copy()
    g["geometry"] = g.geometry.simplify(0.0008, preserve_topology=True)
    by_key = {key(h["lga"]): h for h in hpv}
    feats = []
    for _, row in g.iterrows():
        k = key(row["lganame"])
        assert k in by_key, f"No HPV row for {row['lganame']}"
        geom = row.geometry
        polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
        coords = [[[[round(x, 4), round(y, 4)] for x, y in ring.coords]
                   for ring in [p.exterior, *p.interiors]] for p in polys]
        c = geom.representative_point()
        feats.append({"code": row["lgacode"], "name": row["lganame"], "key": k,
                      "centroid": [round(c.x, 4), round(c.y, 4)], "coords": coords})
    assert len(feats) == len(hpv) == 20, (len(feats), len(hpv))
    for h in hpv:
        h["key"] = key(h["lga"])
    return feats


def main():
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    indicators = read_indicators(wb)
    hpv = read_hpv(wb)
    geo = read_geo(hpv)
    add_dummy(indicators, hpv)
    data = {
        "title": "Lagos State Adolescent & Young People Health Scorecard",
        "period": "2025",
        "source": XLSX.name,
        "proofOfConcept": True,
        "domains": [{"id": did, "sheet": s, "name": n, "icon": ic} for s, did, n, ic in DOMAINS],
        "indicators": indicators,
        "hpv": hpv,
        "lgas": geo,
    }
    sc = read_scorecard()
    if sc:
        ids = {i["id"] for i in indicators}
        assert all(x in ids for r in sc["rows"] for x in r["ids"]), "unknown indicator id in SC_MATCH"
        data["scorecard"] = sc
    js = "window.SCORECARD = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (ROOT / "data.js").write_text(js, encoding="utf-8")
    print(f"Wrote data.js: {len(indicators)} indicators, {len(hpv)} LGAs, {len(js)//1024} KB")
    for i in indicators:
        p = "—" if i["pct"] is None else f"{i['pct']:.2f}%"
        flag = ("D" if i["dummy"] else " ") + ("L" if i["lga"] else " ")
        print(f"  {i['id']:6} {flag} {i['status']:8} {p:>9}  {i['name'][:60]}")


if __name__ == "__main__":
    main()
