"""One phone page for the store: tap a product seen on the shelf and the 3D design, what fits and the total change.

  python3 shop.py project.txt shelf.txt shopping.html

project.txt is the project file as it is. shelf.txt says what the maker needs and what is on the shelf; example-shelf.txt shows it:

  store: Hardware store, aisle 14
  budget: 45
  need brackets: x 2 ; parts bracket left, bracket right ; holds the board to the wall
  see heavy bracket: for brackets ; $6.48 ; set bracket load = 250 lb, bracket out = 6 in ; made of steel ; good for: heavy pots ;
      watch: needs studs ; where: middle shelf ; check: says 250 lb per pair on the pack
  pick brackets: heavy bracket ; the only pair here rated above your 60 lb
  size bracket load = 0 guess
  check pots within the label's limit (lb): pots <= bracket load

- need: how many ("x 2"), which parts of the project it becomes, and why. A need with nothing seen yet stays on the page as still to find.
- see: one product. "$6.48" was read off the tag; "$6 guess" wasn't; no price means the tag couldn't be read. Never fill one in.
  set: the sizes the label gives, by their names in the project, in mm, cm, in or ft (other units are left alone). If a label leaves
  out a size the others give, leave it out here too: the page then says it can't tell.
  Also: made of, color (#rrggbb), good for, watch, where, check (once for each thing to look at before paying), leave (why not), upgrade (what more money gets).
- pick: your choice and the reason in one sentence. "pick brackets: nothing ; why" is a fair answer.
- size, check and "note danger" lines are added to the project for this page only. "(lb)" after a check's name is its unit.
- draw bracket left: wall bracket    draws an arm on top and a leg down the back, instead of a block. cylinder, tube and ball work too.
Lines that start with two spaces carry on from the line above.
"""
import json, os, re, shutil, subprocess, sys
import mockup as mk

HERE = os.path.dirname(os.path.abspath(__file__))
MM = {"mm": 1, "cm": 10, "m": 1000, "in": 25.4, "ft": 304.8}
BRACKET = {"shape": "pieces", "pieces": [{"at": [0, 0, .88], "size": [1, 1, .12]}, {"at": [0, .85, 0], "size": [1, .15, .9]}, {"at": [.3, .15, .74], "size": [.4, .75, .15]}, {"at": [.3, .55, .55], "size": [.4, .32, .22]}]}


def number(s):
    """12.5, 3/4 and 5 1/2 all work, as labels print them."""
    m = re.fullmatch(r"(?:(\d+)[ -])?(\d+)/(\d+)|(\d*\.?\d+)", s.strip())
    if not m or m[3] and int(m[3]) == 0:
        raise ValueError(s)
    return float(m[4]) if m[4] else int(m[1] or 0) + int(m[2]) / int(m[3])


def read(text, units):
    d = {"title": "", "store": "", "budget": None, "money": "$", "look": "", "needs": [], "draw": {}}
    needs, seen, picks, extra, bad = {}, [], [], [], []
    for line in re.sub(r"\n[ \t]+(?=\S)", " ", text.replace("\r", "")).split("\n"):
        line = line.strip()
        m = re.match(r"(store|budget|look|need|see|pick|draw|size|check|note)\b\s*(.*?)\s*[:=]\s*(.*)$", line, re.I)
        if not line or line.startswith("#"):
            continue
        if not m:
            bad.append("can't read this line: " + line[:70])
            continue
        kind, name, rest = m[1].lower(), m[2].strip().lower(), m[3].strip()
        f = [x.strip() for x in rest.split(";") if x.strip()]
        if kind in ("size", "check", "note"):
            extra.append(line)
        elif kind == "budget":
            b = re.search(r"([^\d\s.]?)\s*([\d,]+(?:\.\d+)?)", rest)
            if b:
                d["budget"], d["money"] = float(b[2].replace(",", "")), b[1] or "$"
            else:
                bad.append("the budget has no number in it")
        elif kind in ("store", "look"):
            d[kind] = rest
        elif kind == "draw":
            d["draw"][name] = BRACKET if rest.lower() == "wall bracket" else {"shape": rest.lower()}
        elif kind == "need":
            n = {"name": name, "many": 1, "parts": [], "say": "", "options": [], "pick": "", "because": "", "id": len(needs)}
            for x in f:
                if re.fullmatch(r"x\s*\d+", x):
                    n["many"] = int(x[1:])
                elif re.match(r"parts?\s", x):
                    n["parts"] = [p.strip().lower() for p in x.split(None, 1)[1].split(",")]
                else:
                    n["say"] = x
            needs[name] = n
        elif kind == "pick":
            picks.append((name, f[0].lower() if f else "", "; ".join(f[1:])))
        else:
            o = {"name": line.split(":")[0][4:].strip(), "price": None, "price_from": "", "set": {}, "check": [], "for": ""}
            for x in f:
                p = re.fullmatch(r"([^\d\s.])\s*([\d,]+(?:\.\d+)?)\s*(guess)?", x)
                k = re.match(r"(for|set|made of|color|good for|watch|where|check|leave|upgrade|photo)\b\s*:?\s*(.+)$", x, re.I)
                if p:
                    o["price"], o["price_from"] = float(p[2].replace(",", "")), p[3] or "printed"
                elif not k:
                    bad.append('%s: can\'t place "%s"' % (o["name"], x[:50]))
                elif k[1].lower() == "check":
                    o["check"].append(k[2])
                elif k[1].lower() == "set":
                    for s in k[2].split(","):
                        q = re.fullmatch(r"\s*(.+?)\s*=\s*([\d./ -]*\d)\s*([a-z]*)\s*", s, re.I)
                        try:
                            u = q[3].lower()
                            o["set"][q[1].lower()] = round(number(q[2]) * (MM[u] / MM[units] if u in MM else 1), 4)
                        except (TypeError, ValueError):
                            bad.append('%s: can\'t read the size "%s"' % (o["name"], s.strip()))
                else:
                    o[{"made of": "made", "good for": "good"}.get(k[1].lower(), k[1].lower())] = k[2]
            seen.append(o)
    for o in seen:
        n = needs.get(o["for"].lower())
        if n:
            n["options"].append(o)
        else:
            bad.append('%s: "for %s" isn\'t one of the needs' % (o["name"], o["for"]))
    for name, what, why in picks:
        n = needs.get(name)
        o = n and next((o for o in n["options"] if o["name"].lower() == what), None)
        if not n or not o and not re.match(r"nothing|none", what):
            bad.append("pick %s: %s isn't there" % (name, what or "nothing named"))
        else:
            n["pick"], n["because"] = o["name"] if o else "", why
    d["needs"] = list(needs.values())
    return d, extra, bad


TRY = """
const D=JSON.parse(require('fs').readFileSync(0,'utf8')),m=readMap(D.project),now=Object.fromEntries(D.needs.map(n=>[n.name,n.pick])),out={bad:[...m.bad],rows:[],others:[],no:[]};
for(const n of D.needs){for(const p of n.parts)if(!m.d.parts.some(q=>q.name===p))out.no.push(`need ${n.name}: the project has no part called "${p}"`);
 for(const o of n.options)for(const k in o.set)if(!m.d.sizes.some(s=>s.name===k))out.no.push(`${o.name}: the project has no size called "${k}"`);else if(!m.d.sizes.find(s=>s.name===k).plain)out.no.push(`${o.name}: "${k}" is a sum in the project, so set one of the sizes it comes from`)}
for(const p in D.draw)if(!m.d.parts.some(q=>q.name===p))out.no.push(`draw: the project has no part called "${p}"`);
const S=shopSums(D,m,now),u=m.d.units;out.bad.push(...S.J.S.err);out.rows=S.rows.map(r=>[r.state,r.say,verdict(r,u)]);out.cost=S.cost;out.lap=S.J.S.clashes.map(c=>`${c.a} and ${c.b} share the same space by ${nice(c.by)} ${u}. Fine if one goes through the other, a mistake if not`);
for(const n of D.needs)for(const o of n.options)if(o.name!==n.pick){const T=shopSums(D,m,{...now,[n.name]:o.name});for(const r of T.rows){const w=S.rows.find(q=>q.name===r.name);if(r.state!=="yes"&&r.state!==w.state)out.others.push(`${o.name}: ${r.say}? ${verdict(r,u)}`)}}
console.log(JSON.stringify(out));"""


def between(s, a, b):
    if s.count(a) != 1 or s.count(b) != 1:
        sys.exit("shop.py can't find its place in a kit file (%s). Use the files that came together in one zip." % a[:40])
    return s[s.index(a):s.index(b)]


def main(a):
    if len(a) < 3 or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if os.path.abspath(a[2]) == os.path.join(HERE, "shop.html"):
        print("shop.html is part of the tool. Give the page another name, such as shopping.html.")
        return 1
    load = lambda f: open(os.path.join(HERE, f), encoding="utf-8").read()
    project = open(a[0], encoding="utf-8").read()
    fence = re.search(r"^```[^\n]*\n(.*?)^```", project, re.S | re.M)
    body = fence[1] if fence else project
    u = re.search(r"^\s*units?\s*:\s*(\w+)", body, re.M | re.I)
    units = u[1].lower() if u and u[1].lower() in MM else "mm"
    d, extra, bad = read(open(a[1], encoding="utf-8").read(), units)
    d["project"] = body.rstrip() + "\n" + "\n".join(extra) + "\n"
    t = re.search(r"^\s*(?:thing|title)\s*:\s*(.+)$", body, re.M | re.I)
    d["title"] = t[1].strip() if t else "Shopping"
    d["key"] = re.sub(r"\W+", "-", (d["title"] + " " + d["store"]).lower())
    d["danger"] = [x.strip() for x in re.findall(r"^\s*note danger[^:\n]*:\s*(.+)$", d["project"], re.M | re.I)]

    page, mock = load("shop.html"), load("mockup.html")
    core = re.sub(r"^if\(typeof (?:require|module)\b.*$", "", load("core.js") + "\n" + load("map-core.js"), flags=re.M)
    sums = between(page, "// ==== sums", "// ==== end of sums")
    if shutil.which("node"):
        r = subprocess.run(["node", "-e", core + sums + TRY], input=json.dumps(d), capture_output=True, text=True)
        if r.returncode:
            print("The sums stopped:\n" + r.stderr[-700:])
            return 1
        o = json.loads(r.stdout)
        bad += o["no"] + o["bad"]
        c = o["cost"]
        print("With your picks: %s%s%.2f before tax%s" % ("at least " if c["unread"] else "", d["money"], c["total"], "" if d["budget"] is None else ", budget %s%.2f" % (d["money"], d["budget"])))
        if d["budget"] is not None and c["total"] > d["budget"]:
            print("  FIX: your picks go over the budget")
        for s, say, v in o["rows"]:
            print("  %s: %s? %s" % ({"no": "FIX", "yes": "ok", "maybe": "SAY SO", "unknown": "SAY SO"}[s], say, v))
        for x in o["lap"][:3]:
            print("  LOOK: " + x)
        if len(o["lap"]) > 3:
            print("  LOOK: and %d more pairs that share a space" % (len(o["lap"]) - 3))
        if o["others"]:
            print("What the others would do:")
            print("\n".join("  " + x for x in o["others"]))
    else:
        print("node isn't here, so nothing was checked. The page does the sums itself; open it and read them.")
    for n in d["needs"]:
        if not n["options"]:
            print("  STILL TO FIND: " + n["name"])
    for b in bad:
        print("  FIX: " + b)
    engine = between(mock, "// ---- matrices", "// ---- moving")
    turning = between(mock, "// ---- turning, zooming, tapping", "if(gl)try{start()}")
    looks = "\n".join(x for x in mock.split("\n") if x.startswith(":root"))
    safe = lambda s: s.replace("</", "<\\/")
    page = mk.lettering(page, d.get("look"))
    for k, v in (("TITLE_HERE", re.sub(r"[<>&]", "", d["title"])), ("LOOKS_HERE", looks), ("MAPCORE_HERE", safe(core)), ("ENGINE_HERE", engine), ("TURNING_HERE", turning), ("DATA_HERE", safe(json.dumps(d, ensure_ascii=False)))):
        page = page.replace(k, v, 1)
    open(a[2], "w", encoding="utf-8").write(page)
    print("Made " + a[2])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
