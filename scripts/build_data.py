"""Build data.js for the Lagos AYP scorecard dashboard.

Reads the combined YAH scorecard workbook (one sheet, all 6 domains: S/N, DOMAIN,
INDICATOR, NUMERATOR, FIGURE, DENOMINATOR, FIGURE, % PERF, bands, Data Source, Comment),
the HPV doses by LGA from the earlier DOM 1..DOM 6 workbook, and the national LGA
boundary SQLite (Lagos State only), and writes ../data.js (window.SCORECARD = {...}).

Usage:
    python3 scripts/build_data.py [yah_1_6domain.xlsx] [lga_boundaries.sqlite] [hpv_by_lga.xlsx]
"""
import json
import re
import sys
from pathlib import Path

import geopandas as gpd
import openpyxl

ROOT = Path(__file__).resolve().parent.parent
XLSX = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "/Users/BusayoFashoto/Desktop/data_1226/yah_1_6domain.xlsx")
GPKG = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(
    "/Users/BusayoFashoto/Desktop/4_april_26/4th_april_2026/boundary_data/lga_15042026.sqlite")
# HPV doses by LGA (table under the indicators in sheet DOM 1 of the earlier workbook).
HPV_XLSX = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(
    "/Users/BusayoFashoto/Desktop/repo/YAH SCORECARD INDICATORS (1) (1).xlsx")

# Rating rules, one per indicator row in workbook order, grouped by domain.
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

# Domains in workbook order (column DOMAIN); the workbook's own names are kept.
DOMAINS = [
    ("DOM 1", "d1", "heart"),
    ("DOM 2", "d2", "activity"),
    ("DOM 3", "d3", "building"),
    ("DOM 4", "d4", "book"),
    ("DOM 5", "d5", "scale"),
    ("DOM 6", "d6", "smile"),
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

# Column positions (0-based) in the combined sheet.
C_SN, C_DOM, C_IND, C_NUML, C_NUM, C_DENL, C_DEN, C_SRC, C_COM = 0, 1, 2, 3, 4, 5, 6, 11, 12
# A "source" that is really a band label (one row has its bands shifted one column right).
BAND_RE = re.compile(r"^[<>]?\s*\d+(\.\d+)?\s*(-\s*\d+(\.\d+)?)?\s*%?$")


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


def read_rows(wb):
    """Indicator rows of the combined sheet, grouped by domain (name carried down column B)."""
    ws = wb.worksheets[0]
    hdr = [clean(c) for c in next(ws.iter_rows(max_row=1, values_only=True))]
    assert hdr[C_IND] == "INDICATOR" and hdr[C_DOM] == "DOMAIN", hdr
    groups, dom = [], None
    for r in ws.iter_rows(min_row=2, values_only=True):
        r = list(r) + [None] * 14
        if not clean(r[C_IND]):
            continue
        if clean(r[C_DOM]):
            dom = clean(r[C_DOM])
            if not groups or groups[-1][0].lower() != dom.lower():
                groups.append((dom, []))
        assert dom, "indicator row before the first domain"
        groups[-1][1].append(r)
    return groups


def read_indicators(wb):
    groups = read_rows(wb)
    assert len(groups) == len(DOMAINS), [g[0] for g in groups]
    out, names = [], []
    for (dname, found), (sheet, did, _) in zip(groups, DOMAINS):
        names.append(dname)
        rules = RULES[sheet]
        assert len(rules) == len(found), (dname, len(rules), len(found))
        for k, (r, (rule, band, basis)) in enumerate(zip(found, rules)):
            numv, denv = r[C_NUM], r[C_DEN]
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
            src, com = clean(r[C_SRC]), clean(r[C_COM])
            if isinstance(src, str) and BAND_RE.match(src):
                src = None
            if src == "No Evidence":
                com, src = "No evidence provided.", None
            out.append({
                "id": f"{did}-{k + 1}",
                "domain": did,
                "name": SHORT.get(f"{did}-{k + 1}", clean(r[C_IND])),
                "sheetName": clean(r[C_IND]),
                "numLabel": clean(r[C_NUML]),
                "num": n,
                "denLabel": clean(r[C_DENL]),
                "den": d,
                "pct": pct,
                "status": status,
                "rule": list(rule),
                "band": band,
                "basis": basis,
                "source": src if isinstance(src, str) or src is None else str(src),
                "comment": com if isinstance(com, str) or com is None else str(com),
                "note": note,
            })
    return out, names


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


def build_scorecard(indicators, names):
    """Scorecard page rows: every indicator of the workbook, in workbook order, by domain."""
    dnum = {did: ix + 1 for ix, (_, did, _) in enumerate(DOMAINS)}
    rows = [{"group": dnum[i["domain"]], "area": names[dnum[i["domain"]] - 1], "name": i["sheetName"],
             "numLabel": i["numLabel"], "denLabel": i["denLabel"], "ids": [i["id"]]} for i in indicators]
    return {"title": "Lagos State adolescent & young people health indicators by domain",
            "file": XLSX.name, "rev": f"{XLSX.stem}:{len(rows)}", "rows": rows}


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
    indicators, names = read_indicators(wb)
    hpv = read_hpv(openpyxl.load_workbook(HPV_XLSX, data_only=True))
    geo = read_geo(hpv)
    add_dummy(indicators, hpv)
    data = {
        "title": "Lagos State Adolescent & Young People Health Scorecard",
        "period": "2025",
        "source": XLSX.name,
        "proofOfConcept": True,
        "domains": [{"id": did, "sheet": s, "name": n, "icon": ic} for (s, did, ic), n in zip(DOMAINS, names)],
        "indicators": indicators,
        "hpv": hpv,
        "lgas": geo,
    }
    data["scorecard"] = build_scorecard(indicators, names)
    js = "window.SCORECARD = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (ROOT / "data.js").write_text(js, encoding="utf-8")
    print(f"Wrote data.js: {len(indicators)} indicators, {len(hpv)} LGAs, {len(js)//1024} KB")
    for i in indicators:
        p = "—" if i["pct"] is None else f"{i['pct']:.2f}%"
        flag = ("D" if i["dummy"] else " ") + ("L" if i["lga"] else " ")
        print(f"  {i['id']:6} {flag} {i['status']:8} {p:>9}  {i['name'][:60]}")


if __name__ == "__main__":
    main()
