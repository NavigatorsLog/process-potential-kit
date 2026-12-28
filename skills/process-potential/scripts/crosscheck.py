#!/usr/bin/env python3
"""Compare a packet of finished drawing files with each other.

Compares places where the same fact is written twice: hole table, fastener
(rivet nut, insert) list, hole coordinates, bend table, DXF flat pattern,
bill of materials (.xlsx or .csv) and, where supplied, the STEP model.

  python3 crosscheck.py FOLDER [--out report.md] [--json report.json]

Files are grouped by name: PART.pdf, PART.dxf, PART.step belong together.
Tables the PDF reader cannot find can be typed into plain CSV files instead:
  PART.holes.csv      dia,qty,use
  PART.fasteners.csv  item,type,hole
  PART.coords.csv     id,dia,x,y

Result words:
  DISAGREE     two places give different values
  CHECK        looks odd; a person must decide
  AGREE        compared, and they match
  NOT CHECKED  a file or table needed for this check was missing or unreadable

Python 3.8 or later. Everything except PDF reading uses the standard library.
PDF reading uses the pdftotext program if present, else the free pypdf package.
No network calls. Writes only the files named by --out and --json.
"""
import argparse, collections, csv, json, math, os, re, shutil, subprocess, sys
import xml.etree.ElementTree as ET
import zipfile

NUM = r"-?\d+(?:\.\d+)?"
KINDS = ["rivet nut", "blind rivet", "heat-set insert", "wire thread insert",
         "press nut", "weld nut", "clinch nut", "standoff", "insert", "rivet"]


def f(x):
    return ("%.3f" % float(x)).rstrip("0").rstrip(".")


def near(a, b, tol):
    return abs(a - b) <= tol + 1e-9


def rounds_to(a, b):
    """True if two printed numbers agree at the coarser of their precisions."""
    a, b = str(a), str(b)
    p = min(len(s.split(".")[1]) if "." in s else 0 for s in (a, b))
    return abs(float(a) - float(b)) <= 0.5 * 10 ** -p + 1e-9


def printed_size(dia, printed):
    """The one printed size this exact size rounds to, or the size itself.

    A cutting file may hold 29.46 where the sheet prints 29.5. One decimal is
    the coarsest rounding accepted, so 7 and 7.8 never count as the same."""
    if dia in printed:
        return dia
    hit = [p for p in printed
           if near(dia, p, 0.5 * 10 ** -max(1, len(f(p).partition(".")[2])))]
    return hit[0] if len(hit) == 1 else dia


def fastener_key(text):
    """'Rivet nut M5, steel, reduced head' -> ('rivet nut', 'M5')."""
    t = text.lower()
    kind = next((k for k in KINDS if k in t), None)
    if not kind:
        return None
    m = re.search(r"\bm(\d+(?:\.\d+)?)(?:\s*x\s*(%s))?" % NUM, t)
    if m:
        size = "M" + m.group(1)
        if m.group(2) and "insert" in kind:
            size += " x " + m.group(2)
        return kind, size
    m = re.search(r"(%s)\s*x\s*(%s)" % (NUM, NUM), t)
    return (kind, "%s x %s" % m.groups()) if m else (kind, "")


# ---------- readers ----------

def read_pdf(path):
    """Return a list of page texts with the layout kept, or None."""
    if shutil.which("pdftotext"):
        r = subprocess.run(["pdftotext", "-layout", path, "-"],
                           capture_output=True)
        if r.returncode == 0:
            return r.stdout.decode("utf-8", "replace").rstrip("\f").split("\f")
    try:
        import pypdf
        return [p.extract_text(extraction_mode="layout")
                for p in pypdf.PdfReader(path).pages]
    except Exception:
        return None


def parse_pdf(pages, part):
    d = dict(holes=[], fasteners=[], coords=[], bends=[], ids=[], stated={},
             blank=None, unread_bends=[], text="\n".join(pages))
    for n, page in enumerate(pages, 1):
        for line in page.splitlines():
            m = re.search(r"(?:dia|[\u00d8\u2300\u00f8])\.?\s*(%s)\s{2,}(\d+)(?:\s{2,}(\S.*?))?\s*$"
                          % NUM, line)
            if m:
                d["holes"].append((float(m[1]), int(m[2]), m[3] or ""))
            m = re.match(r"\s*(\d+)\s{2,}(\S.*?)\s{2,}(%s)\s{2,}%s\s+%s\s+%s\b"
                         % (NUM, NUM, NUM, NUM), line)
            if m and fastener_key(m[2]):
                d["fasteners"].append((int(m[1]), m[2], float(m[3])))
            for m in re.finditer(r"\b(H\d+)\s+(%s)\s+(%s)\s+(%s)(?=\s|$)"
                                 % (NUM, NUM, NUM), line):
                d["coords"].append((m[1], float(m[2]), float(m[3]), float(m[4])))
            m = re.search(r"\b(B\d+)\s+(UP|DOWN)\s+(%s)\s+(%s)\s+(%s)(?:\s+(\d+))?\s*$"
                          % (NUM, NUM, NUM), line)
            if m:
                d["bends"].append((m[1], m[2], float(m[3]), float(m[4]), float(m[5])))
            m = re.search(r"(?:^|\s{2,})%s\s{2,}(\S+)(?=\s{2,}|\s*$)" % re.escape(part), line)
            if m:
                d["ids"].append((n, "revision", m[1]))
            m = re.search(r"(%s) mm\s{2,}(%s)\s*$" % (NUM, NUM), line)
            if m:
                d["ids"].append((n, "thickness", m[1]))
                d["ids"].append((n, "mass", m[2]))
            m = re.search(r"[Hh]ole diameters?:\s*(.{5,120})", line)
            if m:
                for a, b in re.findall(r"M(\d+)\s+(%s)" % NUM, m[1]):
                    d["stated"]["M" + a] = float(b)
        m = re.search(r"[Bb]lank\s+(%s)\s*x\s*(%s)" % (NUM, NUM), page)
        if m and not d["blank"]:
            d["blank"] = (float(m[1]), float(m[2]))
    # A bend number missing from the middle or end of the table, but printed on
    # the sheet, usually means other text is printed over that row.
    read = {b[0] for b in d["bends"]}
    if read:
        d["unread_bends"] = sorted(set(re.findall(r"\bB\d+\b", d["text"])) - read,
                                   key=lambda b: int(b[1:]))
    return d


def read_dxf(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        L = fh.read().splitlines()
    pairs = [(a.strip(), b.strip()) for a, b in zip(L[::2], L[1::2])]
    d = dict(circles=[], bends=[], outer=[], inner=[], units=None)
    ents, cur, inside = [], None, False
    for i, (c, v) in enumerate(pairs):
        if v == "$INSUNITS" and i + 1 < len(pairs):
            d["units"] = pairs[i + 1][1]
        if c == "2" and pairs[i - 1] == ("0", "SECTION"):
            inside = v == "ENTITIES"
            continue
        if not inside:
            continue
        if c == "0":
            cur = [v, []]
            ents.append(cur)
        elif cur:
            cur[1].append((c, v))
    polys = []
    for typ, g in ents:
        one = dict(g)
        layer = one.get("8", "").upper()
        if typ == "CIRCLE":
            d["circles"].append((2 * float(one["40"]), float(one["10"]), float(one["20"])))
        elif typ == "LINE" and "BEND" in layer:
            d["bends"].append(tuple(float(one[k]) for k in ("10", "20", "11", "21")))
        elif typ == "LWPOLYLINE":
            xs = [float(v) for c, v in g if c == "10"]
            ys = [float(v) for c, v in g if c == "20"]
            if xs and "BEND" not in layer:
                polys.append((min(xs), min(ys), max(xs), max(ys)))
    if polys:
        polys.sort(key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), reverse=True)
        d["outer"], d["inner"] = polys[0], polys[1:]
    return d


def read_step(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        t = re.sub(r"\s+", "", fh.read())
    if ".MILLI.,.METRE." not in t or "'INCH'" in t.upper():
        return None
    g = lambda name, pos: {round(2 * float(m), 3) for m in re.findall(
        r"=%s\([^;]*?,(%s\.?)%s\);" % (name, r"\d+(?:\.\d*)?(?:E[-+]?\d+)?", pos), t, re.I)}
    return dict(cyl=g("CYLINDRICAL_SURFACE", ""), circ=g("CIRCLE", ""),
                cones=t.count("CONICAL_SURFACE("))


def read_table_file(path):
    """Return {sheet name: rows of strings} from .xlsx or .csv."""
    if path.lower().endswith(".csv"):
        with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:
            return {"csv": [list(r) for r in csv.reader(fh)]}
    M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    out = {}
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(M + "si"):
                shared.append("".join(t.text or "" for t in si.iter(M + "t")))
        rel = {r.get("Id"): r.get("Target") for r in
               ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        for s in ET.fromstring(z.read("xl/workbook.xml")).iter(M + "sheet"):
            target = rel[s.get(R)].lstrip("/")
            target = target if target.startswith("xl/") else "xl/" + target
            rows = []
            for r in ET.fromstring(z.read(target)).iter(M + "row"):
                row = []
                for c in r.findall(M + "c"):
                    col = 0
                    for ch in re.match(r"[A-Z]+", c.get("r"))[0]:
                        col = col * 26 + ord(ch) - 64
                    row += [""] * (col - len(row))
                    v = c.find(M + "v")
                    if c.get("t") == "s" and v is not None:
                        row[col - 1] = shared[int(v.text)]
                    elif c.get("t") == "inlineStr":
                        row[col - 1] = "".join(t.text or "" for t in c.iter(M + "t"))
                    elif v is not None and v.text:
                        row[col - 1] = v.text
                rows.append(row)
            out[s.get("name")] = rows
    return out


def bom_records(book):
    """Turn every sheet with a recognisable header row into dictionaries."""
    recs = []
    for sheet, rows in book.items():
        head = None
        for r in rows:
            low = [str(c).strip().lower() for c in r]
            if head is None:
                if any(c.startswith(("qty", "quantity")) for c in low) and any(
                        c.startswith(("part", "item", "drawing")) for c in low):
                    head = low
                continue
            if any(low):
                rec = dict(zip(head, [str(c).strip() for c in r]))
                rec["_sheet"] = sheet
                recs.append(rec)
    return recs


def col(rec, *starts):
    for k, v in rec.items():
        if k.startswith(starts) and v:
            return v
    return ""


# ---------- checks ----------

class Report:
    def __init__(self):
        self.rows = []

    def add(self, part, check, word, text):
        self.rows.append(dict(part=part, check=check, result=word, detail=text))


def check_part(R, part, files, bom, limit_k):
    pdf = dxf = step = None
    if "pdf" in files:
        pages = read_pdf(files["pdf"])
        if pages and any(p.strip() for p in pages):
            pdf = parse_pdf(pages, part)
        else:
            R.add(part, "Drawing PDF", "NOT CHECKED", "no text could be read (a scan, or no PDF reader installed). Type the tables into %s.holes.csv and the other CSV files, or install pypdf" % part)
    gone = [n for n, k in (("drawing PDF", "pdf"), ("DXF", "dxf"), ("STEP model", "step")) if k not in files]
    if gone:
        R.add(part, "Files", "NOT CHECKED", "not supplied: " + ", ".join(gone))
    d = pdf or dict(holes=[], fasteners=[], coords=[], bends=[], ids=[],
                    stated={}, blank=None, unread_bends=[], text="")
    for kind, conv in (("holes", lambda r: (float(r["dia"]), int(r["qty"]), r.get("use") or "")),
                       ("fasteners", lambda r: (int(r["item"]), r["type"], float(r["hole"]))),
                       ("coords", lambda r: (r["id"], float(r["dia"]), float(r["x"]), float(r["y"])))):
        if kind in files:
            with open(files[kind], newline="", encoding="utf-8-sig") as fh:
                d[kind] = [conv(r) for r in csv.DictReader(fh)]
    if "dxf" in files:
        try:
            dxf = read_dxf(files["dxf"])
        except Exception as e:
            R.add(part, "DXF file", "NOT CHECKED", "could not be read: %s" % e)
        if dxf and dxf["units"] not in ("4", None):
            R.add(part, "DXF units", "NOT CHECKED",
                  "the DXF is not marked as millimetres, so it was not compared")
            dxf = None
    if "step" in files:
        step = read_step(files["step"])
        if step is None:
            R.add(part, "STEP model", "NOT CHECKED", "not in millimetres, or not readable")

    table, coords, fast = d["holes"], d["coords"], d["fasteners"]
    src = {}
    if table:
        c = collections.Counter()
        for dia, q, _ in table:
            c[round(dia, 2)] += q
        src["hole table"] = c
    if coords:
        src["coordinate list"] = collections.Counter(round(h[1], 2) for h in coords)
    if dxf:
        exact = collections.Counter(round(h[0], 2) for h in dxf["circles"])
        printed = set().union(*src.values()) if src else set()
        src["DXF circles"], rounded = collections.Counter(), []
        for dia, q in exact.items():
            p = printed_size(dia, printed)
            src["DXF circles"][p] += q
            if p != dia:
                rounded.append("%s printed as %s" % (f(dia), f(p)))

    # 1. hole counts by diameter
    names = list(src)
    miss = [n for n in ("hole table", "coordinate list", "DXF circles") if n not in src]
    if len(names) < 2:
        R.add(part, "Hole counts", "NOT CHECKED", "needs two of: hole table, coordinate list, DXF. Missing: %s" % ", ".join(miss))
    else:
        bad = False
        for dia in sorted(set().union(*src.values())):
            if len({src[n][dia] for n in names}) > 1:
                bad = True
                R.add(part, "Hole counts", "DISAGREE", "dia %s: %s" % (
                    f(dia), "; ".join("%s %d" % (n, src[n][dia]) for n in names)))
        if not bad:
            R.add(part, "Hole counts", "AGREE", "%d holes, same sizes and counts in %s%s%s" % (
                sum(src[names[0]].values()), ", ".join(names),
                "" if not miss else " (not available: %s)" % ", ".join(miss),
                "" if not (dxf and rounded) else ". Rounded on the sheet: " + "; ".join(sorted(rounded))))

    # 1b. one circle inside another: a cutter follows both, so the larger one wins
    if dxf and dxf["circles"]:
        rings = collections.Counter()
        cs = sorted(dxf["circles"])
        for i, (small, x, y) in enumerate(cs):
            for big, x2, y2 in cs[i + 1:]:
                if big - small > 0.02 and math.hypot(x - x2, y - y2) <= 0.05:
                    rings[(round(small, 2), round(big, 2))] += 1
        for (small, big), n in sorted(rings.items()):
            R.add(part, "Circles inside circles", "CHECK", "%d places have a dia %s circle inside a dia %s circle in the DXF. If both are on a cutting layer, the hole is cut at %s. A countersink should be a note, not a cut line" % (n, f(small), f(big), f(big)))

    # 2. hole positions
    if coords and dxf and dxf["circles"]:
        ox, oy = dxf["outer"][:2] if dxf["outer"] else (0, 0)
        left, lost = list(dxf["circles"]), []
        for h in coords:
            hit = min(left, key=lambda c: math.hypot(c[1] - ox - h[2], c[2] - oy - h[3]), default=None)
            if hit and math.hypot(hit[1] - ox - h[2], hit[2] - oy - h[3]) <= 0.15:
                left.remove(hit)
            else:
                lost.append(h[0])
        if lost:
            R.add(part, "Hole positions", "DISAGREE", "no DXF circle within 0.15 mm of the listed position for: " + ", ".join(lost[:20]))
        else:
            R.add(part, "Hole positions", "AGREE", "all %d listed positions have a DXF circle within 0.15 mm" % len(coords))
    else:
        R.add(part, "Hole positions", "NOT CHECKED", "needs a coordinate list and a DXF with circles")

    # 3. fasteners against holes
    holes = src.get("DXF circles") or src.get("hole table") or src.get("coordinate list")
    if fast and holes:
        need = collections.Counter()
        first = collections.defaultdict(list)
        for item, typ, dia in fast:
            k = (fastener_key(typ), round(dia, 2))
            need[k] += 1
            first[k].append(item)
        used = {round(x[2], 2) for x in fast}
        free = [(a, q) for a, q, u in table if not u and round(a, 2) not in used]
        ok = True
        for (key, dia), n in sorted(need.items(), key=str):
            total = sum(v for (k, x), v in need.items() if x == dia)
            if holes[dia] < total:
                ok = False
                hint = [x for x in free if x[1] == total - holes[dia]]
                R.add(part, "Fasteners against holes", "DISAGREE",
                      "%s %s: %d listed (items %s to %s) with hole dia %s, but the part has %d holes of that size.%s" % (
                          key[0], key[1], n, first[(key, dia)][0], first[(key, dia)][-1], f(dia), holes[dia],
                          " Likely the %d holes drawn at dia %s, which have no stated use." % (hint[0][1], f(hint[0][0])) if hint else
                          " Hole sizes on the part: %s." % ", ".join("%s (%d)" % (f(a), b) for a, b in sorted(holes.items()))))
        for a, q, use in table:
            k = fastener_key(use)
            if k:
                n = sum(1 for x in fast if fastener_key(x[1]) == k)
                n_at = sum(1 for x in fast if fastener_key(x[1]) == k and near(x[2], a, 0.02))
                if n_at and n_at < q:
                    ok = False
                    R.add(part, "Fasteners against holes", "DISAGREE", "hole table calls %d holes of dia %s '%s', but only %d are listed" % (q, f(a), use, n))
        if ok:
            R.add(part, "Fasteners against holes", "AGREE", "%d listed fasteners have enough holes of the stated size" % len(fast))
        for size, dia in d["stated"].items():
            for x in fast:
                k = fastener_key(x[1])
                if k and k[1] == size and not near(x[2], dia, 0.02):
                    R.add(part, "Fastener hole size against note", "DISAGREE", "item %d (%s) has hole %s, the note says %s for %s" % (x[0], k[0], f(x[2]), f(dia), size))
    else:
        R.add(part, "Fasteners against holes", "NOT CHECKED", "no fastener list found" if not fast else "no hole data found")

    # 4. holes with no use
    if table:
        for a, q, use in table:
            if not use:
                R.add(part, "Hole use", "CHECK", "%d holes of dia %s have no stated use" % (q, f(a)))
    else:
        R.add(part, "Hole use", "NOT CHECKED", "no hole table found")

    # 5. bends
    if d["bends"] and dxf:
        merged = []
        for x1, y1, x2, y2 in dxf["bends"]:
            L = math.hypot(x2 - x1, y2 - y1)
            if not L:
                continue
            nx, ny = -(y2 - y1) / L, (x2 - x1) / L
            if nx < -1e-6 or (abs(nx) <= 1e-6 and ny < 0):
                nx, ny = -nx, -ny
            c = nx * x1 + ny * y1
            for m in merged:
                if abs(m[0] - nx) < 1e-3 and abs(m[1] - ny) < 1e-3 and abs(m[2] - c) < 0.05:
                    m[3].append(L)
                    break
            else:
                merged.append([nx, ny, c, [L]])
        # A bend may be drawn as one line or as several on the same axis.
        pieces = [x for m in merged for x in m[3]]
        sums = [sum(m[3]) for m in merged if len(m[3]) > 1]
        bad = []
        pool, spool = list(pieces), list(sums)
        for b in d["bends"]:
            for P in (pool, spool):
                hit = next((x for x in P if near(x, b[4], 0.75)), None)
                if hit is not None:
                    P.remove(hit)
                    break
            else:
                bad.append(b)
        if bad:
            R.add(part, "Bend lengths", "CHECK", "no DXF bend line of the stated length for %s. DXF bend lines: %s" % (
                ", ".join("%s (%s)" % (b[0], f(b[4])) for b in bad), ", ".join(f(round(x, 1)) for x in sorted(pieces))))
        else:
            R.add(part, "Bend lengths", "AGREE", "%d bends match DXF bend lines" % len(d["bends"]))
    else:
        R.add(part, "Bend lengths", "NOT CHECKED", "needs a bend table and a DXF with a layer named BEND")

    # 6. holes close to bends (a rule of thumb, never an error)
    thick = next((float(v) for _, k, v in d["ids"] if k == "thickness"), None)
    if dxf and dxf["bends"] and dxf["circles"] and thick:
        rin = max([b[3] for b in d["bends"]] or [thick])
        lim = limit_k * thick + rin
        hits = collections.defaultdict(list)
        for dia, x, y in dxf["circles"]:
            best = 1e9
            for x1, y1, x2, y2 in dxf["bends"]:
                L2 = (x2 - x1) ** 2 + (y2 - y1) ** 2
                t = max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / L2)) if L2 else 0
                best = min(best, math.hypot(x - x1 - t * (x2 - x1), y - y1 - t * (y2 - y1)))
            if best - dia / 2 < lim:
                hits[round(dia, 2)].append(best - dia / 2)
        if hits:
            R.add(part, "Holes near bends", "CHECK", "hole edge closer to a bend line than %s mm (rule of thumb: %s x thickness + inside radius; ask the shop): %s" % (
                f(lim), f(limit_k), "; ".join("%d of dia %s, nearest %.1f mm" % (len(v), f(k), min(v)) for k, v in sorted(hits.items()))))
        else:
            R.add(part, "Holes near bends", "AGREE", "no hole edge closer than %s mm to a bend line" % f(lim))
    else:
        R.add(part, "Holes near bends", "NOT CHECKED", "needs a DXF with bend lines and holes, and a printed thickness")

    # 7. openings that are not round
    if dxf and dxf["inner"] and pdf:
        nums = {float(x) for x in re.findall(NUM, d["text"])}
        lone = []
        for b in dxf["inner"]:
            w, h = b[2] - b[0], b[3] - b[1]
            if not any(near(n, w, 0.06) or near(n, h, 0.06) for n in nums):
                lone.append("%s x %s" % (f(round(w, 1)), f(round(h, 1))))
        if lone:
            R.add(part, "Openings without a size", "CHECK", "openings in the DXF whose size is not printed on the drawing: " + ", ".join(lone))
        else:
            R.add(part, "Openings without a size", "AGREE", "every opening has at least one side printed on the drawing")
    elif not (dxf and pdf):
        R.add(part, "Openings without a size", "NOT CHECKED", "needs the drawing and the DXF")

    # 8. blank size
    if d["blank"] and dxf and dxf["outer"]:
        o = dxf["outer"]
        w, h = o[2] - o[0], o[3] - o[1]
        same = near(w, d["blank"][0], 0.15) and near(h, d["blank"][1], 0.15)
        R.add(part, "Blank size", "AGREE" if same else "DISAGREE", "drawing %s x %s, DXF %.1f x %.1f" % (f(d["blank"][0]), f(d["blank"][1]), w, h))
    else:
        R.add(part, "Blank size", "NOT CHECKED", "needs a printed blank size and a DXF outline")

    # 9. drawing or DXF hole sizes against the 3D model
    if step and holes:
        odd = []
        for dia, q in sorted((exact if dxf and exact else holes).items()):
            if not any(near(dia, c, 0.03) for c in step["cyl"]):
                edge = any(near(dia, c, 0.03) for c in step["circ"])
                odd.append("dia %s (%d holes)%s" % (f(dia), q, ": the model has this size only as an edge, not as a hole wall. "
                           "It may be the outer edge of a countersink; check the real hole size" if edge and step["cones"] else ": not in the model"))
        R.add(part, "Holes against 3D model", "DISAGREE" if odd else "AGREE", "; ".join(odd) or "every hole size exists as a hole wall in the model")
    else:
        R.add(part, "Holes against 3D model", "NOT CHECKED", "no STEP file in millimetres, or no hole data")

    # 10. identity on the sheets and against the BOM
    for k in ("revision", "thickness", "mass"):
        vals = sorted({v for _, kk, v in d["ids"] if kk == k})
        if len(vals) > 1:
            R.add(part, "Title blocks", "DISAGREE", "%s differs between sheets: %s" % (k, ", ".join(vals)))
    ids = {k: v for _, k, v in d["ids"]}
    if files.get("_rev") and ids.get("revision") and files["_rev"] != ids["revision"]:
        R.add(part, "File name", "DISAGREE", "file name says revision %s, title block says %s" % (files["_rev"], ids["revision"]))
    if bom is None:
        R.add(part, "Part against BOM", "NOT CHECKED", "no BOM supplied")
        return fast
    rows = [r for r in bom if re.search(r"(?<![\w.-])%s(?![\w-]|\.\w)" % re.escape(part), col(r, "part", "item", "drawing"))]
    if not rows:
        R.add(part, "Part against BOM", "CHECK", "no BOM line has this part number")
        return fast
    r, diffs, same = rows[0], [], []
    for label, key, b in (("revision", "revision", col(r, "rev")), ("thickness", "thickness", col(r, "thick")), ("mass", "mass", col(r, "mass each", "weight each"))):
        a = ids.get(key)
        if not a or not b:
            continue
        try:
            eq = rounds_to(a, b)
        except ValueError:
            eq = a == b
        (same if eq else diffs).append("%s: drawing %s, BOM %s" % (label, a, b))
    if d["bends"] and col(r, "bends").isdigit():
        told, got, lost = int(col(r, "bends")), len(d["bends"]), d["unread_bends"]
        if told != got and lost and told == got + len(lost):
            R.add(part, "Bend count", "NOT CHECKED", "bend rows that could not be read: %s. Something may be printed over them. With them the count matches the BOM (%d). Look at the sheet" % (", ".join(lost), told))
        else:
            (same if told == got else diffs).append("bends: drawing %d, BOM %d" % (got, told))
    listed = collections.Counter(fastener_key(x[1]) for x in fast)
    inbom = collections.Counter()
    for k, v in r.items():
        if "per part" in k:
            for n, t in re.findall(r"(\d+)\s*x\s*([A-Za-z][^,;]*)", v):
                inbom[fastener_key(t)] += int(n)
    if fast or inbom:
        for k in sorted(set(listed) | set(inbom), key=str):
            (same if listed[k] == inbom[k] else diffs).append("%s: drawing %d, BOM %d" % (" ".join(k) if k else "other", listed[k], inbom[k]))
    if diffs:
        R.add(part, "Part against BOM", "DISAGREE", "; ".join(diffs))
    elif same:
        R.add(part, "Part against BOM", "AGREE", "; ".join(same))
    else:
        R.add(part, "Part against BOM", "NOT CHECKED", "the part is on the BOM, but no shared value could be read")
    return fast


def check_bom(R, bom, parts, fast_by_part):
    seen = collections.defaultdict(list)
    for r in bom:
        p = col(r, "part number", "part no", "part", "drawing")
        if p:
            seen[p].append(r)
    for p, rs in seen.items():
        if len(rs) > 1:
            R.add("BOM", "Repeated part numbers", "CHECK", "%s is on %d lines (%s)" % (p, len(rs), "; ".join("rev %s" % col(r, "rev") if col(r, "rev") else r["_sheet"] for r in rs)))
    # totals per part against the summary
    tot, qty = collections.Counter(), {}
    for r in bom:
        q = col(r, "qty", "quantity")
        p = col(r, "part number", "part no", "part", "drawing")
        if p and re.fullmatch(r"\d+(\.0)?", q or ""):
            qty.setdefault(p, int(float(q)))
        for k, v in r.items():
            if "per part" in k and re.fullmatch(r"\d+(\.0)?", q or ""):
                for n, t in re.findall(r"(\d+)\s*x\s*((?:[A-Za-z])[^,;]*)", v):
                    key = fastener_key(t) or ("heat-set insert", re.sub(r"\s+", " ", t.strip()))
                    tot[key] += int(n) * int(float(q))
    summ = collections.Counter()
    for r in bom:
        it = col(r, "item")
        k = fastener_key(it) if it else None
        q = col(r, "qty", "quantity")
        if k and re.fullmatch(r"\d+(\.0)?", q or ""):
            summ[k] += int(float(q))
    both = [k for k in tot if k in summ]
    for k in sorted(both):
        R.add("BOM", "Per-part counts against summary", "AGREE" if tot[k] == summ[k] else "DISAGREE",
              "%s: parts add up to %d, summary says %d" % (" ".join(k), tot[k], summ[k]))
    if not both:
        R.add("BOM", "Per-part counts against summary", "NOT CHECKED", "no 'per part' column and summary to compare")
    # hole sizes in the BOM against the drawings
    drawn = collections.defaultdict(set)
    for fs in fast_by_part.values():
        for x in fs:
            drawn[fastener_key(x[1])].add(round(x[2], 2))
    told = collections.defaultdict(set)
    for r in bom:
        k = fastener_key(col(r, "item") or "")
        m = re.search(r"hole dia\w*\s*(%s)" % NUM, " ".join(str(v) for v in r.values()))
        if k and m:
            told[k].add(round(float(m[1]), 2))
    for k in sorted(set(drawn) & set(told), key=str):
        ok = drawn[k] == told[k]
        R.add("BOM", "Fastener hole size", "AGREE" if ok else "DISAGREE", "%s: drawings %s, BOM %s" % (" ".join(k), "/".join(map(f, sorted(drawn[k]))), "/".join(map(f, sorted(told[k])))))
    if not set(drawn) & set(told):
        R.add("BOM", "Fastener hole size", "NOT CHECKED", "no fastener has a hole size both on a drawing and in the BOM")
    # full descriptions (head type), only when every part with fasteners was supplied
    owners = {col(r, "part number", "part no", "part", "drawing") for r in bom
              if any("per part" in k and "rivet" in v.lower() for k, v in r.items())}
    missing = sorted(o for o in owners if o not in parts)
    if missing:
        R.add("BOM", "Fastener descriptions", "NOT CHECKED", "needs every drawing that has rivet nuts or rivets; not supplied: " + ", ".join(missing))
    elif owners:
        desc = lambda t: ("countersunk " if "countersunk" in t.lower() else "") + ("flat" if "flat" in t.lower() else "reduced" if "reduced" in t.lower() else "plain")
        a, b = collections.Counter(), collections.Counter()
        for p, fs in fast_by_part.items():
            for x in fs:
                a[(fastener_key(x[1]), desc(x[1]))] += qty.get(p, 1)
        for r in bom:
            it = col(r, "item")
            if it and fastener_key(it) and "rivet" in it.lower() and re.fullmatch(r"\d+(\.0)?", col(r, "qty", "quantity") or ""):
                b[(fastener_key(it), desc(it))] += int(float(col(r, "qty", "quantity")))
        listed = {k[0] for k in b}
        for k in sorted(set(a) | set(b), key=str):
            if k[0] in listed and a[k] != b[k]:
                R.add("BOM", "Fastener descriptions", "DISAGREE", "%s, %s head: drawings %d, BOM %d" % (" ".join(k[0]), k[1], a[k], b[k]))


def group(folder):
    parts, bom, skipped = {}, [], []
    names = sorted(os.path.join(dp, n) for dp, _, ns in os.walk(folder) for n in ns)
    stems = {}
    for p in names:
        n = os.path.basename(p)
        m = re.match(r"(.+?)\.(holes|fasteners|coords)\.csv$", n, re.I)
        if m:
            stems.setdefault(m[1], {})[m[2].lower()] = p
            continue
        s, e = os.path.splitext(n)
        e = {".stp": ".step"}.get(e.lower(), e.lower())
        if e in (".pdf", ".dxf", ".step"):
            stems.setdefault(s, {})[e[1:]] = p
        elif e in (".xlsx", ".csv") and re.search(r"bom|bill|parts?.?list", n, re.I):
            bom.append(p)
        else:
            skipped.append(n)
    for s, fs in stems.items():
        m = re.match(r"(.+?)[_ -]rev[_ .-]?([A-Za-z0-9]+)(?:[_ -].*)?$", s)
        name = m[1] if m else s
        if m:
            fs["_rev"] = m[2]
        if name in parts:
            for k, v in fs.items():
                parts[name].setdefault(k, v)
        else:
            parts[name] = fs
    return parts, bom, skipped


def main():
    ap = argparse.ArgumentParser(description="Cross-check a drawing packet.")
    ap.add_argument("folder")
    ap.add_argument("--out", help="also write the report here (Markdown)")
    ap.add_argument("--json", help="also write the results here (JSON)")
    ap.add_argument("--bend-factor", type=float, default=2.0, help="holes near bends: limit = factor x thickness + inside radius")
    a = ap.parse_args()
    if not os.path.isdir(a.folder):
        sys.exit("Not a folder: " + a.folder)
    parts, boms, skipped = group(a.folder)
    if not parts and not boms:
        sys.exit("Nothing to compare: no .pdf, .dxf, .step, table CSV or BOM found in " + a.folder)
    R = Report()
    bom = None
    for p in boms:
        try:
            bom = (bom or []) + bom_records(read_table_file(p))
        except Exception as e:
            R.add("BOM", "BOM file", "NOT CHECKED", "%s could not be read: %s" % (os.path.basename(p), e))
    fast = {}
    for part, fs in sorted(parts.items()):
        fast[part] = check_part(R, part, fs, bom, a.bend_factor)
    if bom:
        check_bom(R, bom, parts, fast)
    else:
        R.add("BOM", "All BOM checks", "NOT CHECKED", "no BOM file (.xlsx or .csv with 'bom' in its name) could be read")
    count = collections.Counter(r["result"] for r in R.rows)
    out = ["# Cross-check report", "",
           "Script comparison only. Not a human check. A DISAGREE says that two places differ, not which one is right.",
           "", "Parts: %d. " % len(parts) + ", ".join("%s: %d" % (w, count[w]) for w in ("DISAGREE", "CHECK", "AGREE", "NOT CHECKED")) + "."]
    if skipped:
        out.append("Files not used: " + ", ".join(skipped) + ".")
    for w in ("DISAGREE", "CHECK", "NOT CHECKED", "AGREE"):
        rows = [r for r in R.rows if r["result"] == w]
        if rows:
            out += ["", "## " + w, "", "| Part | Check | Detail |", "|---|---|---|"]
            out += ["| %s | %s | %s |" % (r["part"], r["check"], r["detail"].replace("|", "/")) for r in rows]
    text = "\n".join(out) + "\n"
    print(text)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(R.rows, fh, indent=1)


if __name__ == "__main__":
    main()
