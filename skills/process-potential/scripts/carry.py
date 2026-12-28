"""Carries a picked idea into the project file, so sizes are copied and never retyped, and checks later that the two still agree.

  python3 carry.py inventory.txt ideas.json "The seesaw"               prints the block of facts to start the project file with
  python3 carry.py inventory.txt ideas.json "The seesaw" project.txt   names every part, size or source that no longer matches

The second one needs node, as draw.py does.
"""
import json, math, os, re, subprocess, sys
import energy, mockup as mk

HERE = os.path.dirname(os.path.abspath(__file__))
num = mk.num
clean = lambda s: re.sub(r"\s+", " ", re.sub(r"[,;:=+*/()]", " ", s)).strip()
READ = """const M=require(process.argv[1]),m=M.readMap(require('fs').readFileSync(process.argv[2],'utf8'));
console.log(JSON.stringify(M.judge(m).S.boxes.filter(b=>!m.gone.has(b.name)).map(b=>({name:b.name,at:b.box.map(q=>q[0]),size:b.box.map(q=>q[1]-q[0])}))))"""


def sides(t):
    """The three sizes of an inventory thing under plain names, longest first. Equal ones share a name."""
    s = sorted(t["size"], reverse=True)
    names = {1: ["size"], 2: ["long", "across"] if s[1] == s[2] else ["across", "thick"], 3: ["long", "wide", "thick"]}[len(set(s))]
    return dict(zip(sorted(set(s), reverse=True), [clean("%s %s" % (t["name"], n)) for n in names]))


def size_line(t, v, name):
    why = "inventory" + (", photo %s" % t["photo"] if t["photo"] else "")
    if t["size_from"] in ("guess", "scaled"):
        return "size %s = %s guess %s..%s ; %s%s" % (name, num(v), num(max(0, v - t["tol"])), num(v + t["tol"]), "scaled from a photo, " if t["size_from"] == "scaled" else "by eye, ", why)
    return "size %s = %s %s%s ; %s" % (name, num(v), t["size_from"], " +/- " + num(t["tol"]) if t["tol"] else "", why)


def block(x, ideas, things):
    sizes, parts = {}, []
    for p in x["parts"]:
        if p["shape"] == "line" or p.get("unknown"):
            parts.append("note %s: %s" % (clean(p["id"]), "size not known yet" if p.get("unknown") else "about %s mm of %s" % (num(math.ceil(math.dist(p["from"], p["to"]))), p.get("use") or p.get("made", "line"))))
            continue
        t = things.get((p.get("use") or "").lower())
        side = sides(t) if t and t["size"] else {}
        own = []
        for v in p["size"]:
            n = side.get(v)
            if n:
                sizes[n] = size_line(t, v, n)
            own.append(n or num(v))
        parts.append("part %s: %s at %s" % (clean(p["id"]), " x ".join(own), ", ".join(num(p["at"][k]) for k in range(3))))
    out = ["thing: " + clean(x["name"]), "units: mm", *sizes.values(), "choice idea = " + clean(x["name"]), *parts]
    held = ["%s: %s" % (p["id"], p["held_by"]) for p in x["parts"] if p.get("held_by")]
    if held:
        out.append("note how it holds together: " + " | ".join(held))
    out.append("note one full use: " + " | ".join("%s: %s" % (k, v) for k, v in x["use"]))
    if x["risk"]:
        out.append("note most likely to go wrong: " + x["risk"])
    if x["try"]:
        out.append("note hand try still to do: " + x["try"])
    out += ["note energy %s: %s" % (clean(f["name"]), energy.words(f)) for f in x["flows"]]
    out += ["note force estimate%s: %s" % ("" if i == 0 else " %d" % (i + 1), w) for i, w in enumerate(x["force"])]
    out += ["note danger %d: %s" % (i + 1, w) for i, w in enumerate(x["warn"])]
    for p in x["parts"]:
        if p.get("into") and p["shape"] != "line":
            out.append("note inside %s: %s" % (clean(p["id"]), " | ".join(map(clean, [p["into"]] if isinstance(p["into"], str) else p["into"]))))
    for y in ideas:
        if y is not x:
            out += ["note %s: %s" % (clean(y["name"]), y["say"] or "another idea"), "gone %s ; another idea was picked" % clean(y["name"])]
    out.append("rests on idea: " + ", ".join(clean(p["id"]) for p in x["parts"]))
    return "\n".join(out)


def compare(x, things, file):
    r = subprocess.run(["node", "-e", READ, os.path.join(HERE, "map-core.js"), file], capture_output=True, text=True)
    if r.returncode:
        return ["the project file couldn't be read: " + r.stderr[-300:]]
    d, say = json.loads(r.stdout), []
    have = {q["name"].lower(): q for q in d}
    for p in x["parts"]:
        if p["shape"] == "line" or p.get("unknown"):
            continue
        q = have.pop(clean(p["id"]).lower(), None)
        if not q:
            say.append("%s is in the mockup and not in the project file" % p["id"])
            continue
        for w, a, b in (("size", p["size"], q["size"]), ("place", p["at"], q["at"])):
            if any(abs(i - j) > 0.6 for i, j in zip(a, b)):
                say.append("%s, %s: %s in the mockup, %s in the project file" % (p["id"], w, " x ".join(map(num, a)), " x ".join(map(num, b))))
    say += ["%s is in the project file and not in the mockup" % q["name"] for q in have.values()]
    text = open(file, encoding="utf-8").read()
    for t in {p["use"].lower(): things[p["use"].lower()] for p in x["parts"] if (p.get("use") or "").lower() in things}.values():
        for v, n in (sides(t) if t["size"] else {}).items():
            m = re.search(r"^size %s\s*=\s*([\d.]+)\s+(\w+)" % re.escape(n), text, re.M | re.I)
            if m and (abs(float(m[1]) - v) > 0.6 or (m[2] == "guess") != (t["size_from"] in ("guess", "scaled"))):
                say.append("%s: %s %s in the project file, %s %s in the inventory. Put the newer one in both" % (n, m[1], m[2], num(v), t["size_from"]))
    return say


def main(a):
    if len(a) < 3:
        print(__doc__)
        return 0
    things, *_ = mk.inventory(open(a[0], encoding="utf-8").read())
    d = json.load(open(a[1], encoding="utf-8"))
    looks = {k.lower(): v for k, v in d.get("looks", {}).items()}
    ideas = [mk.idea(q, things, looks) for q in d["ideas"]]
    x = next((q for q in ideas if q["name"].lower() == a[2].lower()), None)
    if not x:
        print("No idea is called %s. There are: %s" % (a[2], ", ".join(q["name"] for q in ideas)))
        return 1
    if len(a) == 3:
        print(block(x, ideas, things))
        return 0
    say = compare(x, things, a[3])
    for w in say:
        print("  DIFFERS: " + w)
    print("%d differences. " % len(say) + ("Settle each one: the newest measurement wins, in every file." if say else "The mockup, the inventory and the project file agree."))
    return 1 if say else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
