"""From a parts inventory and a few ideas to one page of 3D mockups the maker can turn, play and tap.

  python3 mockup.py inventory.txt                          reads the inventory and says what is missing
  python3 mockup.py inventory.txt ideas.json mockups.html  checks the ideas against it and makes the page
  python3 mockup.py inventory.txt ideas.json build.html steps.txt    the same page, with the building or testing steps in it, a picture for each
  python3 mockup.py inventory.txt ideas.json --film parts.json       checks the ideas and writes the parts for the separate film tool

mockup.md describes both files. Everything here is a sum on rough sizes. It says nothing about strength or safety.
"""
import glob, itertools, json, math, os, re, sys
import energy, howto, level

HERE = os.path.dirname(os.path.abspath(__file__))
FROM = "measured|printed|chosen|scaled|guess"
SHAPES = "box cylinder cone ball tray tube ring gear bracket line pieces".split()
num = lambda v: ("%.1f" % v).rstrip("0").rstrip(".")


def inventory(text):
    """One 'have' line a thing. Returns the things, the lines it can't read, and what is still missing."""
    things, bad, gaps = {}, [], []
    for n, raw in enumerate(text.split("\n"), 1):
        line = re.sub(r"\*\*|`", "", raw).strip().lstrip("-*• ").strip()
        m = re.match(r"have\s+(.+?)\s*:\s*(.+)$", line, re.I)
        if not m:
            if re.match(r"have\b", line, re.I):
                bad.append("Line %d, \"%s\": write it as 'have name: how many ; made of ... ; size ... ; ...'" % (n, line[:50]))
            continue
        name = m[1].lower()
        if name in things:
            bad.append('Line %d: "%s" is there twice' % (n, name))
            continue
        bits = [b.strip() for b in m[2].split(";") if b.strip()]
        t = dict(name=name, many=bits[0], count=None, made="", size=None, tol=0, size_from="", weight=None,
                 weight_from="", good="", watch="", danger="", photo="", note=[])
        q = re.search(r"\d+", bits[0])
        t["count"] = int(q[0]) if q else None
        for b in bits[1:]:
            k = re.match(r"(made of|size|weight|good for|watch|danger|photo)\b\s*:?\s*(.+)$", b, re.I)
            if not k:
                t["note"].append(b)
                continue
            w, v = k[1].lower(), k[2]
            src = re.search(r"\b(%s)\b" % FROM, v, re.I)
            if w == "size":
                tol = re.search(r"(?:\+/-|±)\s*([\d.]+)", v)
                d = re.match(r"([\d.]+)\s*(?:mm)?\s*[x×]\s*([\d.]+)\s*(?:mm)?\s*[x×]\s*([\d.]+)", v)
                if d:
                    t["size"] = [float(x) for x in d.groups()]
                    t["tol"] = float(tol[1]) if tol else 0
                    t["size_from"] = src[1].lower() if src else "guess"
                    if t["size_from"] in ("guess", "scaled") and not tol:
                        gaps.append('%s: a size off a photo needs "+/-", how far off it could be' % name)
                elif not re.match(r"not (yet )?known", v, re.I):
                    bad.append('Line %d, %s: a size is width x depth x height in mm, or "not known"' % (n, name))
            elif w == "weight":
                d = re.match(r"([\d.]+)\s*(kg|g)\b", v, re.I)
                if d:
                    t["weight"] = float(d[1]) * (1000 if d[2].lower() == "kg" else 1)
                    t["weight_from"] = src[1].lower() if src else "guess"
            else:
                t[{"made of": "made", "good for": "good"}.get(w, w)] = v
        miss = [w for w, v in (("how many", t["count"] is not None), ("made of", t["made"]), ("size", t["size"]),
                               ("weight", t["weight"]), ("good for", t["good"]), ("watch", t["watch"] or t["danger"])) if not v]
        if miss:
            gaps.append("%s: no %s" % (name, ", ".join(miss)))
        things[name] = t
    return things, bad, gaps


# ---- where things are after a tilt or a move: 3 x 4 matrices, x right, y away, z up
def turn(axis, at, deg):
    k = "xyz".index(axis)
    u, v = (k + 1) % 3, (k + 2) % 3
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    m = [[float(i == j) for j in range(3)] for i in range(3)]
    m[u][u] = m[v][v] = c
    m[v][u], m[u][v] = s, -s
    return [m[r] + [at[r] - sum(m[r][j] * at[j] for j in range(3))] for r in range(3)]


def times(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(3)) + (a[r][3] if c == 3 else 0) for c in range(4)] for r in range(3)]


def put(m, p):
    return [sum(m[r][k] * p[k] for k in range(3)) + m[r][3] for r in range(3)]


ONE = [[1.0, 0, 0, 0], [0, 1.0, 0, 0], [0, 0, 1.0, 0]]


def pose(part, moves, done):
    """Earlier moves carry later ones: list the arm before the thing that turns on the arm."""
    m = ONE
    h = part.get("hangs")
    if h:                                                # it goes where that point goes, and stays upright
        q = put(pose({**h["part"], "tilt": None}, moves, done), h["at"])
        m = [ONE[r][:3] + [q[r] - h["at"][r]] for r in range(3)]
    for i, v in enumerate(moves):
        if part["id"] not in v["parts"] or not done.get(i):
            continue
        k = done[i]
        if v.get("deg"):
            m = times(m, turn(v["axis"], v["at"], v["deg"] * k))
        if v.get("slide"):
            m = times(m, [ONE[r][:3] + [v["slide"][r] * k] for r in range(3)])
    t = part.get("tilt")
    return times(m, turn(t["axis"], t.get("at") or part["mid"], t["deg"])) if t else m


def corners(part, m):
    b = part["box"]
    if part.get("ends"):
        return part["ends"]
    return [put(m, [b[k][q[k]] for k in range(3)]) for q in itertools.product((0, 1), repeat=3)]


def hull(pts):
    pts = sorted(set((round(x, 3), round(y, 3)) for x, y in pts))
    if len(pts) < 3:
        return pts
    side = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    def half(ps):
        h = []
        for p in ps:
            while len(h) > 1 and side(h[-2], h[-1], p) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    return half(pts) + half(pts[::-1])


def string(parts, moves, done):
    """A string or wire tied to things that move: each end goes where its thing goes."""
    by = {p["id"]: p for p in parts}
    for p in parts:
        if p.get("tied"):
            e = []
            for k in ("from", "to"):
                q = by.get(p["tied"].get(k))
                # the tie point is given where things start, so only the moves count, not the thing's own tilt
                e.append(put(pose({**q, "tilt": None}, moves, done), p[k]) if q else p[k])
            p["ends"], p["now"] = e, math.dist(*e)


def rope(p, a, b, still):
    """Where a string lies. It keeps its length: when its ends come together it goes slack, falls, and lies on the table and on boxes that stand still. rope() in mockup.html is the same sum."""
    L, N, w = math.dist(p["from"], p["to"]), 16, p.get("thick", 2) / 2
    g = L / N
    if math.dist(a, b) > L * .995:
        return [a, b]
    bow = lambda A: [[a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - .8 * A * math.sin(math.pi * t), a[2] + (b[2] - a[2]) * t - .6 * A * math.sin(math.pi * t)] for t in (i / N for i in range(N + 1))]
    lo, hi = 0, L
    for _ in range(24):
        m = (lo + hi) / 2
        q = bow(m)
        lo, hi = (m, hi) if sum(map(math.dist, q, q[1:])) < L else (lo, m)
    Q = bow(lo)

    def pull(i, j, d, least=False):
        v = [Q[j][c] - Q[i][c] for c in range(3)]
        n = math.hypot(*v) or 1e-6
        if least and n >= d:
            return
        f, e, h = (n - d) / n, 0 if i == 0 else .5 if j < N else 1, 0 if j == N else .5 if i else 1
        for c in range(3):
            Q[i][c] += v[c] * f * e
            Q[j][c] -= v[c] * f * h

    for s in range(100):
        for q in Q[1:-1]:
            q[2] -= g * .1 if s < 70 else 0
        for _ in range(10):
            for i in range(N):
                pull(i, i + 1, g)
            for i in range(N - 1):
                pull(i, i + 2, g * 1.5, True)          # string doesn't fold flat on itself
            for q in Q[1:-1]:
                q[2] = max(q[2], w)
                for B in still:
                    out = [q[0] - B[0][0] + w, B[0][1] + w - q[0], q[1] - B[1][0] + w, B[1][1] + w - q[1], B[2][1] + w - q[2]]
                    m = min(out)
                    if m > 0 and q[2] >= B[2][0]:
                        f = out.index(m)
                        q[2 if f == 4 else f // 2] += m if f % 2 or f == 4 else -m
    return Q


def balance(parts, moves, done):
    """How far the middle of the weight is inside the feet, in mm. Negative: it tips."""
    W, c, feet = 0, [0, 0], []
    for p in parts:
        if p.get("apart"):
            continue
        m = pose(p, moves, done)
        q = [sum(v) / 2 for v in zip(*p["ends"])] if p.get("ends") else put(m, p["mid"])
        W += p["grams"]
        c = [c[i] + q[i] * p["grams"] for i in (0, 1)]
        feet += [(x, y) for x, y, z in corners(p, m) if z < 1.5]
    h = hull(feet)
    if not W or len(h) < 3:
        return None
    c = [v / W for v in c]
    return min(((h[(i + 1) % len(h)][0] - a[0]) * (c[1] - a[1]) - (h[(i + 1) % len(h)][1] - a[1]) * (c[0] - a[0]))
               / (math.dist(a, h[(i + 1) % len(h)]) or 1) for i, a in enumerate(h))


def forces(parts, moves, things):
    """What each move has to lift or tip, from the weights alone. Weights nobody has measured may be 30% out, so it gives a range."""
    say = []
    off = lambda p: 0 if things.get((p.get("use") or "").lower(), {}).get("weight_from") in ("measured", "printed") else 0.3
    for i, v in enumerate(moves):
        done = {j: 1 for j in range(i) if not moves[j].get("back")}
        load = [p for p in parts if p["grams"] and (p["id"] in v["parts"] or (p.get("hangs") or {}).get("on") in v["parts"])]
        if not load:
            say.append("“%s”: no weights are known for what moves, so nothing can be said about force." % v["name"])
        elif v.get("deg") and v["axis"] != "z":
            k, sign = (0, 1) if v["axis"] == "y" else (1, -1)
            sign *= 1 if v["deg"] > 0 else -1
            need, sure, start, ease = -1e9, -1e9, None, 1e9
            for s in range(11):
                # how hard gravity holds it back, in gram-millimetres round the hinge. Below 0, gravity does the work
                t = [(-sign * p["grams"] * (put(pose(p, moves, {**done, i: s / 10}), p["mid"])[k] - v["at"][k]), off(p)) for p in load]
                mid, slack = sum(a for a, _ in t), sum(abs(a) * o for a, o in t)
                need, sure, ease = max(need, mid), max(sure, mid + slack), min(ease, mid)
                start = start or (mid - slack, mid, mid + slack)
            if sure < 0:
                say.append("“%s”: on these weights it goes by itself, with about %s g to spare 100 mm out from the hinge, and more than %s g if the weights are off." % (v["name"], num(round(-need / 100)), num(math.floor(-sure / 100))))
            elif start[0] < 0 < start[2]:
                say.append("“%s”: too close to call. It is nearly in balance, so small weights decide whether it goes. Try it by hand." % v["name"])
            elif ease < 0:
                say.append("“%s”: it needs a push, about %s g at 100 mm from the hinge, then gravity takes over." % (v["name"], num(math.ceil(need / 100))))
            else:
                say.append("“%s”: it takes about %s kg·cm to turn, as much as %s g hung 100 mm out. Look for a motor rated at least %s, twice the most it should need." % (
                    v["name"], " to ".join(dict.fromkeys("%.2g" % (max(0, q) / 1e4) for q in (need, sure))), num(round(max(0, need) / 100)), "%.2g" % (sure / 5e3)))
        elif v.get("slide") and v["slide"][2] > 0:
            say.append("“%s”: it lifts about %s g." % (v["name"], num(round(sum(p["grams"] for p in load)))))
    return say


USE = (("rest", "At rest", "before you start it, what holds everything still, and anything stored (sand, water, a spring, a raised weight, a battery) in"),
       ("start", "Start", "what the person does, and what that lets go"),
       ("run", "Running", "what moves, and what keeps it on its path"),
       ("end", "The end", "what stops each moving thing, and where it comes to rest"),
       ("reset", "Again", "how it gets back to the start"))


def full_use(d):
    """One full use, stage by stage. Returns the stages for the page, and the ones nobody has answered."""
    u = d.get("use")
    if isinstance(u, str) and u.strip():                 # "nothing moves": a shelf, a sign
        return [["One full use", u.strip()]], []
    u, said, ask = u or {}, [], []
    for k, name, what in USE:
        v = str(u.get(k) or "").strip()
        if v and not v.startswith("?"):
            said.append([name, v])
        else:
            ask.append('one full use, "%s": %s. %s' % (k, what, "Ask the maker: " + v[1:].strip() if v[1:].strip() else "Answer it from the parts, or ask the maker"))
            said.append([name, "Not worked out yet. " + v[1:].strip()])
    return said, ask


def idea(d, things, looks):
    """Fills in one idea from the inventory. Returns it with what the check found."""
    wrong, ask, parts, used = [], [], [], {}
    names = {}
    for i, raw in enumerate(d.get("parts", [])):
        p = {**looks.get((raw.get("use") or "").lower(), {}), **raw}
        have = things.get((p.get("use") or "").lower())
        say = p.get("name") or p.get("use") or p.get("get") or "part %d" % (i + 1)
        names[say] = names.get(say, 0) + 1
        p["name"] = say
        p["id"] = p.get("id") or (say if names[say] == 1 else "%s %d" % (say, names[say]))
        if p.get("use") and not have:
            wrong.append('%s: "%s" isn\'t in the inventory. Add it there, or write "get" for something still to find or buy' % (say, p["use"]))
        if not p.get("use") and not p.get("get"):
            wrong.append('%s: say "use" and its inventory name, or "get" for something still to find or buy' % say)
        shape = p.setdefault("shape", "pieces" if p.get("pieces") else "box")
        if shape not in SHAPES:
            wrong.append("%s: no shape is called %s. There are: %s" % (say, shape, ", ".join(SHAPES)))
            p["shape"] = "box"
        if shape == "line":
            a, b, r = p["from"], p["to"], p.get("thick", 2) / 2
            p["box"] = [[min(a[k], b[k]) - r, max(a[k], b[k]) + r] for k in range(3)]
            p["size"] = [math.dist(a, b), 2 * r, 2 * r]
            own = have and have["size"]
            if own and math.dist(a, b) > max(own) + have["tol"] and not p.get("joined"):
                wrong.append("%s: drawn %s mm long, but the longest you have is %s" % (say, num(math.dist(a, b)), num(max(own))))
        else:
            size = p.get("size") or (have and have["size"])
            if not size:
                ask.append("%s: its size isn't known, so it is drawn as a plain 40 mm box" % say)
                size, p["shape"], p["unknown"] = [40, 40, 40], "box", True
            elif have and have["size"] and p.get("size"):
                own, now, t = sorted(have["size"]), sorted(p["size"]), have["tol"] + 0.6
                if p.get("cut"):
                    if any(a > b + t for a, b in zip(now, own)):
                        wrong.append("%s: cut to %s, which is bigger than the one you have (%s)" % (say, " x ".join(map(num, p["size"])), " x ".join(map(num, have["size"]))))
                elif any(abs(a - b) > t for a, b in zip(now, own)):
                    wrong.append('%s: drawn at %s, but yours is %s. Turning it is fine. If it gets cut, add "cut"' % (say, " x ".join(map(num, p["size"])), " x ".join(map(num, have["size"]))))
            p["size"] = size
            p["box"] = [[p["at"][k], p["at"][k] + size[k]] for k in range(3)]
        p["mid"] = [(a + b) / 2 for a, b in p["box"]]
        g = p.get("grams", have and have["weight"])
        if g is None:
            ask.append("%s: no weight, so it is left out of the balance sum" % say)
        p["grams"] = g or 0
        if have:
            used[have["name"]] = used.get(have["name"], 0) + p.get("count", 1)
            if have["danger"]:
                wrong.append("%s: the inventory says danger: %s" % (say, have["danger"]))
        p["guess"] = not have or have["size_from"] in ("", "guess", "scaled")
        if not p.get("held_by"):
            ask.append("%s: nothing says what holds it" % say)
        parts.append(p)
    ids = {p["id"] for p in parts}
    moves = []
    for v in d.get("moves", []):
        lost = [x for x in v.get("parts", []) if x not in ids]
        if lost:
            wrong.append("%s: no part is called %s" % (v.get("name", "a move"), ", ".join(lost)))
        moves.append({**v, "parts": [x for x in v.get("parts", []) if x in ids]})
    for n, k in used.items():
        if things[n]["count"] is not None and k > things[n]["count"]:
            wrong.append("%s: this uses %d and you have %s" % (n, k, things[n]["many"]))
    # clashes and the floor, at rest and after each move in turn
    states = [("at rest", {})] + [("after “%s”" % v["name"], {j: 1 for j in range(i + 1) if not moves[j].get("back") or j == i}) for i, v in enumerate(moves)]
    seen, margin = set(), []
    by = {p["id"]: p for p in parts}
    for p in parts:
        h = p.get("hangs")
        if h and (h.get("on") not in by or by[h["on"]].get("hangs")):
            wrong.append('%s: "hangs" names the part it hangs on, and that one can\'t be hanging too' % p["id"])
            p["hangs"] = None
        elif h:
            h["part"] = by[h["on"]]
    for p in parts:
        for k, w in (p.get("tied") or {}).items():
            if w not in ids or k not in ("from", "to") or p["shape"] != "line":
                wrong.append('%s: "tied" is for a line, and names the parts its "from" and "to" ends are fixed to. No part is called %s' % (p["id"], w))
                p["tied"] = None
                break
    for when, done in states:
        string(parts, moves, done)
        for p in parts:
            if p.get("tied") and p["now"] > math.dist(p["from"], p["to"]) * 1.05 + 2 and (p["id"], "long") not in seen:
                seen.add((p["id"], "long"))
                wrong.append("%s would have to stretch from %s to %s mm %s" % (p["id"], num(math.dist(p["from"], p["to"])), num(p["now"]), when))
            low = min(q[2] for q in corners(p, pose(p, moves, done)))
            if low < -1.5 and (p["id"], "low") not in seen:
                seen.add((p["id"], "low"))
                wrong.append("%s goes %s mm through the table %s" % (p["id"], num(-low), when))
        b = balance(parts, moves, done)
        if b is not None:
            margin.append((b, when))
    for a, b in itertools.combinations([p for p in parts if not p.get("tilt") and p["shape"] != "line"], 2):
        if b["id"] in a.get("into", []) or a["id"] in b.get("into", []):
            continue
        over = [min(a["box"][k][1], b["box"][k][1]) - max(a["box"][k][0], b["box"][k][0]) for k in range(3)]
        if min(over) > 1:
            wrong.append('%s and %s take up the same space, by %s mm. If one goes inside the other, say so with "into"' % (a["id"], b["id"], num(min(over))))
    for p in parts:                                      # a round thing's box has corners that are outside it
        for q in (by.get(w) for w in ([p["into"]] if isinstance(p.get("into"), str) else p.get("into") or [])):
            if not q or q["shape"] not in ("tube", "cylinder", "ring", "cone") or (q.get("axis") or "z") != "z" or p.get("tilt") or q.get("tilt"):
                continue
            room = min(q["size"][:2]) / 2 - (q.get("wall") or 0)
            if p["shape"] == "line":
                far = max(math.dist(e[:2], q["mid"][:2]) for e in (p["from"], p["to"])) + p.get("thick", 2) / 2
            elif all(s.get("shape") in ("tube", "cylinder", "ring", "cone", "ball") for s in (p["pieces"] if p["shape"] == "pieces" else [p])):
                far = math.dist(p["mid"][:2], q["mid"][:2]) + max(p["size"][:2]) / 2
            else:
                far = max(math.dist((a, b), q["mid"][:2]) for a in p["box"][0] for b in p["box"][1])
            if far > room + 0.6:
                wrong.append("%s doesn't fit inside %s: it reaches %s mm past the round wall" % (p["id"], q["id"], num(math.ceil(far - room))))
    stand = None
    if margin:
        b, when = min(margin)
        stand = ("On these rough weights it tips over %s." % when) if b < 0 else (
            "On these rough weights it stands, with %s mm to spare before it tips. That's on a flat table, with nothing knocking it." % num(b))
        if b < 0:
            wrong.append(stand)
        elif b < 8:
            ask.append("it only just stands: %s mm to spare %s" % (num(b), when))
    else:
        ask.append("the balance can't be worked out: nothing wide enough touches the table, or no weights are known")
    for k, w in (("say", "one sentence on what it does"), ("risk", "what is most likely to go wrong"), ("try", "the quick try by hand")):
        if not d.get(k):
            ask.append('no "%s": %s' % (k, w))
    use, open_ = full_use(d)
    ask += open_
    flows, bad, more, risky = energy.check(d, parts, moves)
    wrong += bad
    ask += more
    return {"flows": flows, "name": d.get("name", "Idea"), "use": use, "say": d.get("say", ""), "risk": d.get("risk", ""), "try": d.get("try", ""), "warn": list(d.get("warn", [])) + risky,
            "parts": parts, "moves": moves, "view": d.get("view", {}), "used": used, "grams": sum(p["grams"] for p in parts if not p.get("apart")), "stand": stand, "force": forces(parts, moves, things), "wrong": wrong, "ask": ask}


def lettering(page, look):
    """Puts the lettering this look uses inside the page, so opening it asks nothing of the internet. fonts-*.css: Open Font License."""
    use = {"gift": "Newsreader|Instrument Sans", "big": "Hepta Slab|Instrument Sans"}.get(look, "Archivo")
    css = [q for f in sorted(glob.glob(os.path.join(HERE, "fonts-*.css"))) for q in open(f, encoding="utf-8").read().splitlines()]
    return page.replace("FONTS_HERE", "\n".join(q for q in css if re.search("'(%s)'" % use, q[:80])))


def main(a):
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    things, bad, gaps = inventory(open(a[0], encoding="utf-8").read())
    print("The inventory holds %d kinds of thing. %d sizes are measured or printed, %d were scaled from something of known size, and the rest are guesses or not known." % (
        len(things), sum(t["size_from"] in ("measured", "printed") for t in things.values()), sum(t["size_from"] == "scaled" for t in things.values())))
    for b in bad:
        print("  FIX THIS LINE: " + b)
    for g in gaps:
        print("  STILL MISSING: " + g)
    for t in things.values():
        if t["danger"]:
            print("  WARNING to say in the chat: %s: %s" % (t["name"], t["danger"]))
    if len(a) < 2:
        return 1 if bad else 0
    d = json.load(open(a[1], encoding="utf-8"))
    looks = {k.lower(): v for k, v in d.get("looks", {}).items()}
    ideas = [idea(x, things, looks) for x in d["ideas"]]
    for x in ideas:
        print("\n%s: %d parts, about %s g" % (x["name"], len(x["parts"]), num(x["grams"])))
        for w in x["wrong"]:
            print("  FIX: " + w)
        for w in x["ask"]:
            print("  OPEN: " + w)
        if x["stand"]:
            print("  " + x["stand"])
        for w in x["force"]:
            print("  ESTIMATE " + w)
    if len(a) > 3 and a[2] == "--film":
        with open(a[3], "w", encoding="utf-8") as f:
            json.dump({"ideas": ideas, "things": things}, f, ensure_ascii=False)
        print("\nMade %s for film.py." % a[3])
        return 0
    out = a[2] if len(a) > 2 else "mockups.html"
    if len(a) > 3:
        words = howto.steps(open(a[3], encoding="utf-8").read())
        x = next((q for q in ideas if q["name"].lower() == words["idea"].lower()), None if words["idea"] else ideas[0])
        if not x:
            print("\nsteps.txt: no idea is called %s" % words["idea"])
            return 1
        x["steps"], bad, open_ = howto.plan(words, x)
        x["need"] = words["need"]
        x["wrong"] += bad
        print("\nThe steps, for %s: %d" % (x["name"], len(x["steps"])))
        for w in bad:
            print("  FIX: " + w)
        for w in open_:
            print("  OPEN: " + w)
    print()
    for x in ideas:
        x["level"] = level.rate(x)
        print("LEVEL %s: %s" % (x["name"], level.words(x["level"])))
    page = open(os.path.join(HERE, "mockup.html"), encoding="utf-8").read()
    for x in ideas:
        for p in x["parts"]:
            if p.get("hangs"):
                p["hangs"].pop("part", None)
    data = json.dumps({"title": d.get("title", "Mockups"), "look": d.get("look", "bench"), "ideas": ideas, "things": list(things.values())}, ensure_ascii=False)
    title = re.sub(r"[<>&]", "", d.get("title", "Mockups"))
    with open(out, "w", encoding="utf-8") as f:
        f.write(lettering(page, d.get("look")).replace("TITLE_HERE", title).replace("DATA_HERE", data.replace("<", "\\u003c")))
    n = sum(len(x["wrong"]) for x in ideas)
    print("\nMade %s. %s The forces leave out rubbing and wind. Not covered: strength, safety, wiring and joints." % (
        out, "%d thing%s to fix first." % (n, "" if n == 1 else "s") if n else "Nothing failed the sums."))
    print("Look at every idea and press every button before you hand it over.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
