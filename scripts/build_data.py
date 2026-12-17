"""Build data.js for the Lagos AYP scorecard dashboard.

Reads the YAH scorecard workbook (the standard: YAH_updated_workbook_v3.xlsx, one sheet, all
6 domains: S/N, DOMAIN, INDICATOR, NUMERATOR, figure, DENOMINATOR, figure, SCORE, the three
band columns on track / needs attention / off track, Data Source, Comment),
the HPV doses by LGA from the earlier DOM 1..DOM 6 workbook, and the national LGA
boundary SQLite (Lagos State only), and writes ../data.js (window.SCORECARD = {...}).

Usage:
    python3 scripts/build_data.py [YAH_updated_workbook_v3.xlsx] [lga_boundaries.sqlite] [hpv_by_lga.xlsx]
"""
import json
import re
import sys
from pathlib import Path

import geopandas as gpd
import openpyxl

ROOT = Path(__file__).resolve().parent.parent
XLSX = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
    "/Users/BusayoFashoto/Desktop/repo/YAH_Scorecard_review.xlsx")
SHEET = "DOM 1-6 Combined"
GPKG = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(
    "/Users/BusayoFashoto/Desktop/4_april_26/4th_april_2026/boundary_data/lga_15042026.sqlite")
# HPV doses by LGA (table under the indicators in sheet DOM 1 of the earlier workbook).
HPV_XLSX = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(
    "/Users/BusayoFashoto/Desktop/repo/YAH SCORECARD INDICATORS (1) (1).xlsx")

# Rating bands come from the workbook itself: columns I (on track), J (needs attention) and
# K (off track), e.g. "70-100" · "50-69" · "<50" (higher is better) or "<5" · "5-15%" · ">15"
# (lower is better). A row with no bands is reported for context only (not rated).
# The rule passed to the dashboard is
#   ("higher", good, fair): >= good is on track, >= fair needs attention, otherwise off track
#   ("lower",  good, fair): <  good is on track, <= fair needs attention, otherwise off track
#   ("context",)          : reported but not rated
C_GREEN, C_AMBER, C_RED = 8, 9, 10
RANGE_RE = re.compile(r"^(<=|>=|<|>)?\s*(\d+(?:\.\d+)?)\s*%?\s*(?:-\s*(\d+(?:\.\d+)?)\s*%?)?$")


def band_part(v):
    """'70-100`' -> ('range', 70, 100); '<5' -> ('<', 5); None -> None."""
    if v is None:
        return None
    t = re.sub(r"[`'\s]+", " ", str(v)).strip().replace("–", "-")
    m = RANGE_RE.match(t)
    if not m:
        return None
    op, a, b = m.group(1), float(m.group(2)), m.group(3)
    if b is not None:
        lo, hi = sorted((a, float(b)))
        return ("range", lo, hi)
    return (op or "=", a)


def fmt_num(x):
    return f"{x:g}"


def fmt_part(p):
    if p is None:
        return "—"
    if p[0] == "range":
        return f"{fmt_num(p[1])}–{fmt_num(p[2])}%"
    return f"{ {'<': '<', '>': '>', '<=': '≤', '>=': '≥', '=': ''}[p[0]] }{fmt_num(p[1])}%"


def rule_from_bands(g, a, r):
    """(rule, band text, basis) from the green, amber and red band cells."""
    G, A, R = band_part(g), band_part(a), band_part(r)
    if not G:
        return ("context",), "No target set", "none"
    text = " · ".join(fmt_part(x) for x in (G, A, R))
    lower = G[0] in ("<", "<=") or (G[0] == "range" and A and A[0] == "range" and G[1] < A[1])
    if lower:
        good = G[2] + 1e-9 if G[0] == "range" else G[1] + 1e-9 if G[0] == "<=" else G[1]
        if R and R[0] in (">=",):
            fair = R[1] - 1e-9          # off track from this value up
        elif R and R[0] == ">":
            fair = R[1]
        elif R and R[0] == "range":
            fair = R[1] - 1e-9
        elif A:
            fair = A[2] if A[0] == "range" else A[1]
        else:
            fair = good
        return ("lower", round(good, 9), round(fair, 9)), text, "sheet"
    good = G[1]
    fair = (A[1] if A[0] == "range" else A[1]) if A else good
    return ("higher", good, fair), text, "sheet"


# Domains in workbook order (column DOMAIN); the workbook's own names are kept.
DOMAINS = [
    ("DOM 1", "d1", "heart"),
    ("DOM 2", "d2", "activity"),
    ("DOM 3", "d3", "building"),
    ("DOM 4", "d4", "book"),
    ("DOM 5", "d5", "scale"),
    ("DOM 6", "d6", "smile"),
]

# Readable labels by indicator id (position within its domain in the workbook); the sheet
# wording is kept as `sheetName`. Ids that are not listed use the sheet wording.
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
    "d2-3": "Teenagers (15–19) who have ever been pregnant",
    "d2-4": "Adolescents (10–19) among all deliveries",
    "d2-5": "Schools reached with menstrual hygiene education",
    "d3-1": "Adolescents (10–19) receiving 4 ANC visits",
    "d3-2": "Sexual violence cases that are AYP (10–24)",
    "d3-3": "Domestic violence cases that are adolescents (10–24)",
    "d3-4": "State facilities with YFS-trained providers",
    "d3-5": "State facilities accessible to AYP living with disability",
    "d3-6": "State facilities with youth-friendly corners",
    "d3-7": "Maternal deaths among adolescents (10–19)",
    "d3-8": "LGAs/LCDAs with functioning youth-friendly centres",
    "d4-1": "Schools offering Family Life Health Education",
    "d4-2": "AYP who completed primary & secondary school",
    "d4-3": "Out-of-school AYP reached with information",
    "d5-1": "National adolescent health policies domesticated",
    "d5-2": "State TWG meetings on adolescent & youth health held",
    "d5-3": "LGAs/LCDAs that commemorated IAHW",
    "d5-4": "Pregnant teenagers (10–19) enrolled in LASHMA BHCPF",
    "d5-5": "Share of health allocation going to the AYP desk",
    "d5-6": "AYP annual operational plan implementation rate",
    "d6-1": "AYP with someone to talk to about problems",
}
# Sheet wording each label was written for: a workbook whose rows moved or changed falls
# back to its own wording instead of showing a label for a different indicator.
SHORT_CHECK = {
    "d1-3": "hpv", "d1-10": "tb positivity", "d2-3": "pregnant teenagers", "d2-4": "deliveries",
    "d2-5": "menstrual", "d3-1": "anc", "d3-2": "sexual violence", "d3-3": "domestic violence",
    "d3-7": "maternal deaths", "d4-3": "out of school", "d5-4": "bhcpf", "d5-5": "allocation", "d6-1": "someone to talk",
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
    ws = wb[SHEET] if SHEET in wb.sheetnames else wb.worksheets[0]
    hdr = [clean(c) for c in next(ws.iter_rows(max_row=1, values_only=True))]
    assert hdr[C_IND] == "INDICATOR" and hdr[C_DOM] == "DOMAIN" and (hdr[C_NUML] or "").startswith("NUMERATOR"), hdr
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


# Survey sources whose rows give an absolute (reported) percentage, not a numerator and denominator:
# for these the workbook's SCORE column is used as the value.
ABSOLUTE_SOURCES = ("NDHS",)


def read_indicators(wb):
    groups = read_rows(wb)
    assert len(groups) == len(DOMAINS), [g[0] for g in groups]
    out, names = [], []
    for (dname, found), (sheet, did, _) in zip(groups, DOMAINS):
        names.append(dname)
        for k, r in enumerate(found):
            iid = f"{did}-{k + 1}"
            rule, band, basis = rule_from_bands(r[C_GREEN], r[C_AMBER], r[C_RED])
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
                    note = (f"Denominator not numeric (recorded as “{clean(denv)}”)." if denv
                            else f"Numerator {n:,.0f} reported; no denominator.")
                else:
                    note = "Denominator is zero."
                score = r[7]
                src0 = clean(r[C_SRC]) or ""
                if isinstance(score, (int, float)) and not isinstance(score, bool) and n is None and d is None:
                    if any(a.lower() in src0.lower() for a in ABSOLUTE_SOURCES):
                        pct, status = float(score), rate(rule, float(score))
                        note = f"Absolute value reported by {src0} (survey estimate); there is no numerator or denominator."
                    else:
                        note += f" The workbook gives {score:g}% without a numerator and denominator, so it is not used."
            else:
                pct = n / d * 100
                status = rate(rule, pct)
                if pct > 100:
                    status = "check"
                    note = "Above 100%: numerator and denominator are not on the same population."
            src, com = clean(r[C_SRC]), clean(r[C_COM])
            if isinstance(src, str) and BAND_RE.match(src):
                src = None
            sheet_name = clean(r[C_IND])
            short = SHORT.get(iid)
            if short and iid in SHORT_CHECK and SHORT_CHECK[iid] not in sheet_name.lower():
                short = None
            out.append({
                "id": iid,
                "domain": did,
                "name": sheet_name,  # the workbook's DOM 1-6 Combined name is used across the dashboard
                "short": short,
                "sheetName": sheet_name,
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


# ASKs (recommendations) and the indicators each one addresses, in ASKs-sheet order; [] = State-wide.
ASK_IDS = [["d1-1", "d1-2", "d1-3", "d2-1", "d2-2"], ["d3-6", "d3-8"], [], ["d3-4"], ["d2-5", "d4-1"], ["d1-10"],
           ["d3-1"], ["d3-5"], ["d5-1"], ["d5-3"], ["d5-6"], ["d6-1", "d3-2", "d3-3"]]


def read_reference(wb, indicators):
    """Definition, definition type and note for each indicator from the 'Reference Sheet' tab (same order as the data sheet)."""
    if "Reference Sheet" not in wb.sheetnames:
        return
    rows = [r for r in wb["Reference Sheet"].iter_rows(min_row=3, values_only=True) if clean(r[1]) and clean(r[2])]
    rows = [r for r in rows if clean(r[0]) not in ("KEY",) and clean(r[1]) != "Indicator"][:len(indicators)]
    assert len(rows) == len(indicators), (len(rows), len(indicators))
    codes = re.compile(r"\b(hiv|hbv|hcv|tb)\b")
    dom_ref = [None]
    for i, r in zip(indicators, rows):
        # A reference row naming a different disease than the data row (e.g. HIV in the HCV slot) is a copy error: skip it.
        if set(codes.findall(clean(r[1]).lower())) - set(codes.findall(i["sheetName"].lower())):
            dom_ref[0] = clean(r[0]) or dom_ref[0]
            i["refDomain"] = dom_ref[0]
            print(f"  reference row “{clean(r[1])}” does not match {i['id']} ({i['sheetName']}); definition left blank")
            continue
        dom_ref[0] = clean(r[0]) or dom_ref[0]
        i.update(refDomain=dom_ref[0], refName=clean(r[1]), refSrc=clean(r[5]), definition=clean(r[2]), refNum=clean(r[3]), refDen=clean(r[4]), defType=clean(r[6]), refNote=clean(r[7]))


def read_reference_meta(wb):
    """Title and KEY (definition types) of the 'Reference Sheet' tab."""
    if "Reference Sheet" not in wb.sheetnames:
        return None
    ws, key, on = wb["Reference Sheet"], [], False
    for r in ws.iter_rows(values_only=True):
        a, b = clean(r[0]) if r else None, clean(r[1]) if len(r) > 1 else None
        if a == "KEY":
            on = True
        elif on and a and b:
            key.append([a, b])
    return {"title": clean(ws.cell(1, 1).value), "key": key}


# Definitions supplied where the workbook's Reference Sheet only has a placeholder (agreed with the scorecard owner).
DEF_FILL = {"d1-9": ("Percentage of adolescents tested for hepatitis C (anti-HCV antibody) who tested positive.",
                     "WHO guidelines on hepatitis B and C testing. Lower is better.")}


def fill_definitions(indicators):
    for i in indicators:
        if i["id"] in DEF_FILL and (not i.get("definition") or i["definition"].lower().startswith("claude")):
            i["definition"], note = DEF_FILL[i["id"]]
            i["refNote"] = note


SCSHEET = [None]
WB_COL = {"FF00B050": "good", "FFFFFF00": "fair", "FFC00000": "poor", "FFBFBFBF": "nodata"}


def read_scorecard_sheet(wb, indicators):
    """The workbook's 'Scorecard' sheet: Domain | Indicator | Score (coloured), legend and acronyms in column E."""
    if "Scorecard" not in wb.sheetnames:
        return None
    ws = wb["Scorecard"]
    rows, legend, acr, dom, mode = [], [], [], None, None
    for r in range(3, ws.max_row + 1):
        a, b, c, e = (ws.cell(r, k) for k in (1, 2, 3, 5))
        if clean(a.value):
            dom = clean(a.value)
        if clean(b.value):
            rgb = c.fill.fgColor.rgb if c.fill and c.fill.fill_type else None
            rows.append({"domain": dom, "name": clean(b.value), "wbStatus": WB_COL.get(rgb if isinstance(rgb, str) else "")})
        t = clean(e.value)
        if t:
            if t.upper() == "ACRONYMS":
                mode = "acr"
            elif mode == "acr" and " - " in t:
                acr.append([x.strip() for x in t.split(" - ", 1)])
            elif ":" in t:
                legend.append([x.strip() for x in t.split(":", 1)])
    for i, row in zip(indicators, rows):
        row["id"] = i["id"]
        if row["wbStatus"] and row["wbStatus"] != i["status"]:
            print(f"  scorecard sheet colour differs: {i['id']} workbook={row['wbStatus']} computed={i['status']}")
    return {"title": clean(ws.cell(1, 1).value), "rows": rows, "legend": legend, "acronyms": acr}


def read_asks(wb):
    if "ASKs" not in wb.sheetnames:
        return []
    texts = [clean(r[0]) for r in wb["ASKs"].iter_rows(min_row=3, values_only=True) if clean(r[0])]
    assert len(texts) == len(ASK_IDS), len(texts)
    return [{"text": t, "ids": ids} for t, ids in zip(texts, ASK_IDS)]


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
# State-level only: facility counts, LGA counts, policy, budget and planning measures have no LGA split.
NO_LGA = {"d3-4", "d3-5", "d3-6", "d3-8", "d4-3", "d5-1", "d5-2", "d5-3", "d5-4", "d5-5", "d5-6"}


def add_dummy(indicators, hpv):
    keys = [h["key"] for h in hpv]
    for i in indicators:
        i["dummy"] = False
        if i["status"] == "nodata":
            i.update(num=0, den=0, pct=0, dummy=True, status="nodata",
                     note=(i["note"] + " " if i["note"] else "") + "No data yet: recorded as 0.")
        i["absolute"] = i["num"] is None and i["den"] is None and i["pct"] is not None
        i["lga"] = None
        if i["absolute"] or i["id"] in NO_LGA or i["pct"] is None or i["status"] == "check":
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
    read_reference(wb, indicators)
    fill_definitions(indicators)
    SCSHEET[0] = read_scorecard_sheet(wb, indicators)
    data = {
        "title": "Lagos State Adolescent & Young People Health Scorecard",
        "period": "2025",
        "source": XLSX.name,
        "proofOfConcept": True,
        "domains": [{"id": did, "sheet": s, "name": n, "icon": ic} for (s, did, ic), n in zip(DOMAINS, names)],
        "indicators": indicators,
        "asks": read_asks(wb),
        "hpv": hpv,
        "lgas": geo,
    }
    data["scorecard"] = build_scorecard(indicators, names)
    data["scSheet"] = SCSHEET[0]
    data["refSheet"] = read_reference_meta(wb)
    js = "window.SCORECARD = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (ROOT / "data.js").write_text(js, encoding="utf-8")
    print(f"Wrote data.js: {len(indicators)} indicators, {len(hpv)} LGAs, {len(js)//1024} KB")
    for i in indicators:
        p = "—" if i["pct"] is None else f"{i['pct']:.2f}%"
        flag = ("D" if i["dummy"] else " ") + ("L" if i["lga"] else " ")
        print(f"  {i['id']:6} {flag} {i['status']:8} {p:>9}  {i['name'][:60]}")


if __name__ == "__main__":
    main()
