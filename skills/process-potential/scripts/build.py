#!/usr/bin/env python3
"""One small file about a thing being made; checks, a drawing and a 3D walk from it.

  build.py check  build.json              what fits, what doesn't, what is still a guess
  build.py check  build.json shelf=330    the same with a size changed, to try a fix; the file is not touched
  build.py draw   build.json [out.html]   a drawing sheet: three views, sizes, parts, open items
  build.py walk   build.json [out.html]   a 3D walkthrough page, stop by stop
  build.py match  build.json sizes.txt    compare with sizes measured elsewhere (3D Builds, a model, a tape)
  build.py diff   old.json new.json       what changed, and what to look at again

Python 3.8 or later, no installs, no network. It reports; it never blocks. A mistake in
one line is listed and the rest still runs. It compares numbers. It cannot tell whether
something is strong enough, safe or legal.
"""
import ast, hashlib, html, itertools, json, math, operator, os, re, sys

SOURCES = {
    "measured": "measured on the real thing",
    "printed": "read from a label, data sheet or drawing",
    "chosen": "chosen by the maker",
    "suggested": "Claude’s suggestion, not confirmed by the maker",
    "worked out": "worked out from other sizes",
    "guess": "a guess, nobody has checked it",
    "undecided": "not decided yet",
    "not said": "nobody has said where it came from",
}
GET = {"make": "to make", "made": "to make", "buy": "to buy", "bought": "to buy", "have": "already have"}
SOFT = ("guess", "undecided", "not said")
FIXED = ("measured", "printed", "worked out")   # facts, not things to change to make a sum come out
STEP = {"mm": 1.0, "cm": 0.1, "m": 0.001, "in": 0.125, "ft": 0.01}
MM = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": 25.4, "ft": 304.8}
SIDES = ("left", "right", "front", "back", "bottom", "top", "w", "d", "h")
ROLES = [("make", "whoever makes it"), ("use", "whoever uses it"),
         ("care", "whoever cleans, fixes or refills it"), ("wrong", "someone there when it goes wrong")]
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.USub: operator.neg, ast.UAdd: operator.pos}
CMP = {ast.Lt: ("<", operator.lt), ast.LtE: ("<=", operator.le), ast.Gt: (">", operator.gt),
       ast.GtE: (">=", operator.ge), ast.Eq: ("=", lambda a, b: abs(a - b) < 1e-6)}
FUNCS = {"min": min, "max": max, "abs": abs, "sqrt": math.sqrt,
         "sin": lambda a: math.sin(math.radians(a)), "cos": lambda a: math.cos(math.radians(a)),
         "tan": lambda a: math.tan(math.radians(a))}


class Oops(Exception):
    pass


def num(x):
    return ("%.2f" % (x + 0.0)).rstrip("0").rstrip(".") if abs(x) > 0.004 else "0"


NUMBER_WORDS = dict(zip("one two three four five six seven eight nine ten eleven twelve".split(), range(1, 13)))


def as_list(x):
    return [] if x is None else list(x) if isinstance(x, (list, tuple)) else [x]


class Build:
    def __init__(self, data, trial=None):
        self.data, self.trial, self.notes = data, trial or {}, []
        self.units = data.get("units", "mm")
        if self.units not in MM:
            self.notes.append('units "%s" not known, so treated as mm. Use mm, cm, m, in or ft.' % self.units)
            self.units = "mm"
        self.raw = {}
        for k, s in (data.get("sizes") or {}).items():
            s = dict(s) if isinstance(s, dict) else {"v": s}
            if isinstance(s.get("v"), str):
                s.setdefault("from", "worked out")
            s.setdefault("from", "not said")
            if s["from"] not in SOURCES:
                self.notes.append('size "%s": "%s" is not one of: %s' % (k, s["from"], ", ".join(list(SOURCES)[:-1])))
                s["from"] = "not said"
            self.raw[k] = s
        self.cache, self.busy, self.parts, self.order = {}, [], {}, []
        for i, p in enumerate(as_list(data.get("parts"))):
            pid = str(p.get("id") or p.get("name") or "part%d" % (i + 1))
            if pid in self.parts:
                self.notes.append('two parts are called "%s"; the second was skipped.' % pid)
                continue
            self.parts[pid] = p
            self.order.append(pid)
        self.boxes, self.why = {}, {}

    def rng(self, k):
        r = self.raw[k].get("range")
        try:
            lo, hi = float(r[0]), float(r[1])
            return min(lo, hi), max(lo, hi)
        except (TypeError, ValueError, IndexError):
            return None

    def size(self, k):
        """(value, names it rests on)"""
        if k in self.cache:
            return self.cache[k]
        if k in self.busy:
            raise Oops('"%s" is worked out from itself' % k)
        s = self.raw[k]
        self.busy.append(k)
        try:
            if k in self.trial:
                out = self.trial[k], {k}
            elif s.get("v") is None:
                r = self.rng(k)
                if not r:
                    raise Oops('"%s" has no value yet. Give it a range, so the rest can be tried' % k)
                out = (r[0] + r[1]) / 2, {k}
            elif isinstance(s["v"], str):
                v, deps = self.ev(s["v"])
                out = v, deps | {k}
            else:
                out = float(s["v"]), {k}
        except (TypeError, ValueError):
            raise Oops('"%s" is not a number' % k)
        finally:
            self.busy.pop()
        self.cache[k] = out
        return out

    def ev(self, text):
        if isinstance(text, (int, float)) and not isinstance(text, bool):
            return float(text), set()
        try:
            tree = ast.parse(str(text).strip().replace("×", "*"), mode="eval").body
        except (SyntaxError, ValueError):
            raise Oops('could not read "%s"' % text)
        return self.node(tree, str(text))

    def node(self, n, text):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return float(n.value), set()
        if isinstance(n, ast.Name):
            if n.id in self.raw:
                return self.size(n.id)
            raise Oops('"%s" is not a size in this file' % n.id)
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
            if n.value.id not in self.parts:
                raise Oops('"%s" is not a part in this file' % n.value.id)
            if n.attr not in SIDES:
                raise Oops('"%s.%s": use %s' % (n.value.id, n.attr, ", ".join(SIDES)))
            b, _ = self.box(n.value.id)
            i = SIDES.index(n.attr)
            where, big = self.why[n.value.id][i // 2 if i < 6 else i - 6]
            return ((b[i // 2][i % 2], where | big if i % 2 else where) if i < 6 else (b[i - 6][1] - b[i - 6][0], big))
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            (a, da), (b, db) = self.node(n.left, text), self.node(n.right, text)
            if isinstance(n.op, ast.Div) and b == 0:
                raise Oops('"%s" divides by zero' % text)
            return OPS[type(n.op)](a, b), da | db
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            a, da = self.node(n.operand, text)
            return OPS[type(n.op)](a), da
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCS and n.args and not n.keywords:
            got = [self.node(a, text) for a in n.args]
            try:
                return float(FUNCS[n.func.id](*[g[0] for g in got])), set().union(*[g[1] for g in got])
            except (TypeError, ValueError):
                raise Oops('could not work out "%s"' % text)
        raise Oops('could not read "%s"' % text)

    def box(self, pid):
        """((x0,x1),(y0,y1),(z0,z1)), names it rests on. x right, y away from you, z up."""
        if pid in self.boxes:
            return self.boxes[pid]
        if "part " + pid in self.busy:
            raise Oops('part "%s" is placed by itself' % pid)
        self.busy.append("part " + pid)
        try:
            p, deps, out, why = self.parts[pid], set(), [], []
            at, size = as_list(p.get("at")), as_list(p.get("size"))
            if len(at) != 3 or len(size) != 3:
                raise Oops('part "%s" needs "at": [left, front, bottom] and "size": [width, depth, height]' % pid)
            for a, s in zip(at, size):
                (a, da), (s, ds) = self.ev(a), self.ev(s)
                if s <= 0:
                    raise Oops('part "%s" has a size of %s' % (pid, num(s)))
                deps |= da | ds
                why.append((da, ds))
                out.append((a, a + s))
        finally:
            self.busy.pop()
        self.boxes[pid], self.why[pid] = (tuple(out), deps), why
        return self.boxes[pid]

    def test(self, text):
        """(true or false, the comparison in words, names it rests on, how much room there is)"""
        try:
            tree = ast.parse(str(text).strip(), mode="eval").body
        except (SyntaxError, ValueError):
            raise Oops('could not read "%s"' % text)
        if not isinstance(tree, ast.Compare) or any(type(o) not in CMP for o in tree.ops):
            raise Oops('"%s" needs one of < <= > >= ==' % text)
        got = [self.node(x, text) for x in [tree.left] + tree.comparators]
        ok = all(CMP[type(o)][1](round(a[0], 6), round(b[0], 6)) for o, a, b in zip(tree.ops, got, got[1:]))
        say = {"<": "less than", "<=": "at most", ">": "more than", ">=": "at least", "=": "equal to"}
        shown = " and ".join("%s, needs to be %s %s" % (num(a[0]), say[CMP[type(o)][0]], num(b[0])) for o, a, b in zip(tree.ops, got, got[1:]))
        return ok, shown, set().union(*[g[1] for g in got]), [round(a[0] - b[0], 6) for a, b in zip(got, got[1:])]

    def matters(self, text):
        """The names whose value really changes the outcome; a height that lifts both sides alike drops out."""
        _, _, deps, room = self.test(text)
        keep = set()
        for k in deps:
            if isinstance(self.raw[k].get("v"), str):
                continue
            try:
                if any(Build(self.data, {**self.trial, k: v}).test(text)[3] != room for v in self.other_values(k)):
                    keep.add(k)
            except Oops:
                keep.add(k)
        return keep

    def other_values(self, k):
        """A nudge and both ends of the range: a max() can hide a size until it is big enough to count."""
        return [self.size(k)[0] * 1.07 + 1] + list(self.rng(k) or ())

    def name(self, pid):
        return str(self.parts[pid].get("name") or pid) if pid in self.parts else str(pid)

    def soft(self, deps):
        return sorted(k for k in deps if self.raw[k]["from"] in SOFT)

    def label(self, k):
        return str(self.raw[k].get("name") or k.replace("_", " "))


def filled(data):
    """The same file with {size} in any wording replaced by today's number, so words can't fall behind."""
    b = Build(data)

    def put(m):
        try:
            return num(b.ev(m[1])[0])
        except Oops:
            return m[0]

    def go(x, key=""):
        if isinstance(x, str):
            return x if key in ("v", "test", "id") else re.sub(r"\{([^{}]+)\}", put, x)
        if isinstance(x, dict):
            return {k: go(v, k) for k, v in x.items()}
        return [go(v, key) for v in x] if isinstance(x, list) else x
    return go(data)


def wording(data):
    """Every piece of writing in the file, with a plain name for where it is."""
    out = [("title", data.get("title")), ("description", data.get("for"))]
    for k, s in (data.get("sizes") or {}).items():
        if isinstance(s, dict):
            out += [("%s of size %s" % (w, s.get("name") or k.replace("_", " ")), s.get(w)) for w in ("name", "why", "how")]
    for p in as_list(data.get("parts")):
        out += [("%s of part %s" % (w, p.get("name") or p.get("id")), p.get(w)) for w in ("name", "material", "held_by")]
    for c in as_list(data.get("checks")):
        if isinstance(c, dict):
            out += [("check", c.get("say")), ("reason for a check", c.get("why"))]
    for i, s in enumerate(as_list(data.get("walk")), 1):
        out += [("stop %d" % i, s.get(w)) for w in ("who", "do", "ask", "note")]
    out += [("not drawn", n) for n in as_list(data.get("not_drawn"))]
    return [(w, x) for w, x in out if isinstance(x, str)]


def stale(old, new):
    """Wording in the new file that still carries a number only the old file had."""
    a, b = Build(old), Build(new)
    gone = {}
    for k in a.raw:
        try:
            was, now = num(a.size(k)[0]), num(b.size(k)[0]) if k in b.raw else None
            if was != now:
                gone[was] = (a.label(k), now)
        except Oops:
            pass
    for k in b.raw:   # a number that is still true somewhere is not out of date
        try:
            gone.pop(num(b.size(k)[0]), None)
        except Oops:
            pass
    hits = []
    for where, text in wording(new):
        for m in re.finditer(r"(?<![\w.{])(\d+(?:\.\d+)?|%s)(?![\w.]*\})" % "|".join(NUMBER_WORDS), text, re.I):
            n = num(NUMBER_WORDS.get(m[1].lower()) or float(m[1]))
            if n in gone and n != "1":
                hits.append('%s says "%s"; %s was %s and is now %s' % (where, text, gone[n][0], n, gone[n][1] or "gone"))
                break
    return hits


def needed(b):
    """What the design leans on that is not a part in the file."""
    known = set(b.order) | {b.name(p).lower() for p in b.order}
    out = ["%s (holds %s)" % (b.parts[p]["held_by"], b.name(p)) for p in b.order
           if isinstance(b.parts[p].get("held_by"), str) and b.parts[p]["held_by"].lower() not in known]
    return out + [str(x) for x in as_list(b.data.get("not_drawn"))]


def with_sizes(data, new):
    """A copy of the file with some sizes changed. The original is not touched."""
    d = json.loads(json.dumps(data))
    for k, v in new.items():
        s = d["sizes"][k]
        d["sizes"][k] = {**s, "v": v} if isinstance(s, dict) else v
        if isinstance(s, dict):
            d["sizes"][k].pop("range", None)
    return d


def sums(b, text):
    """The same sum with the numbers put in, so anyone can redo it by hand."""
    def put(m):
        try:
            return m[0] if m[0] in FUNCS else num(b.ev(m[0])[0])
        except Oops:
            return m[0]
    return re.sub(r"[A-Za-z_]\w*(?:\.\w+)?", put, str(text))


def key_of(problem):
    return re.split(r"[:,\n]", problem)[0]


def nearest(b, k, works):
    """The closest value of one size, up or down, that makes works(value) true."""
    v, step, best = b.size(k)[0], STEP[b.units], None

    def good(x):
        try:
            return x > 0 and works(x)
        except Oops:
            return False
    for way in (1, -1):
        bad, gap = v, max(abs(v) * .01, step)
        while gap <= max(abs(v) * 3, step * 50):
            x = v + way * gap
            if good(x):
                for _ in range(40):
                    mid = (bad + x) / 2
                    bad, x = (bad, mid) if good(mid) else (mid, x)
                tidy = (math.ceil(x / step - 1e-6) if way > 0 else math.floor(x / step + 1e-6)) * step
                x = tidy if good(tidy) else x
                if best is None or abs(x - v) < abs(best - v):
                    best = x
                break
            bad, gap = x, gap * 1.35
    return best


def fixes(b, deps, works, name):
    """Single-size changes that clear one problem, each tried on the whole file."""
    before = check(b.data, False)[1]
    found = []
    for k in sorted(deps):
        if b.raw[k]["from"] in FIXED or isinstance(b.raw[k].get("v"), str):
            continue
        x = nearest(b, k, lambda v: works(Build(b.data, {k: v})))
        if x is None:
            continue
        after = check(with_sizes(b.data, {k: x}), False)[1]
        if name in map(key_of, after["problem"]):
            continue
        new = ["no longer true, " + x for x in sorted(set(map(key_of, after["problem"] + after["unread"])) - set(map(key_of, before["problem"] + before["unread"])))]
        # a check that was fine and now only sometimes holds is a cost too
        new += ["no longer certain, " + x for x in sorted(set(map(key_of, after["depends"])) - set(map(key_of, before["depends"])))]
        was = {key_of(x): x.split("\n")[0] for x in before["depends"]}
        new += ["a different range, %s (now %s" % (key_of(x), x.split("\n")[0].split(" It ")[-1].rstrip(".") + ")")
                for x in after["depends"] if key_of(x) in was and x.split("\n")[0] != was[key_of(x)] and " It works" in x]
        found.append((len(new), abs(x / (b.size(k)[0] or 1) - 1), k, x, new))
    out = ["Tried: %s from %s to %s clears it%s. To repeat: check with %s=%s" % (
        b.label(k), num(b.size(k)[0]), num(x),
        ", but it costs you: " + "; ".join(new) if new else " and no other check written in this file changes", k, num(x))
        for _, _, k, x, new in sorted(found)[:2]]
    return "\n".join(out) or "No single size that is free to change clears this. The layout has to change, or a measured size has to be measured again."


def rests(b, k):
    """Everything worked out from size k: (sizes, parts, checks)."""
    sizes, parts, checks = [], [], []
    for j in b.raw:
        try:
            if j != k and k in b.size(j)[1]:
                sizes.append(b.label(j))
        except Oops:
            pass
    for p in b.order:
        try:
            if k in b.box(p)[1]:
                parts.append(b.name(p))
        except Oops:
            pass
    for c in as_list(b.data.get("checks")):
        c = c if isinstance(c, dict) else {"test": c}
        try:
            if k in b.matters(c.get("test")):
                checks.append(str(c.get("say") or c.get("test")))
        except Oops:
            pass
    return sizes, parts, checks


def counted(n, word):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def tries(b, deps):
    """Every mix of the ends of the open ranges (up to 8 of them), so a check is tried at its worst."""
    keys = [k for k in sorted(deps) if b.rng(k) and not isinstance(b.raw[k].get("v"), str)][:8]
    return [dict(zip(keys, mix)) for mix in itertools.product(*[b.rng(k) for k in keys])] if keys else []


def check(data, full=True):
    data = filled(data)
    b = Build(data)
    out = {"problem": [], "depends": [], "guess": [], "ok": [], "unread": list(b.notes), "ask": [], "look": []}
    for k in b.raw:
        try:
            b.size(k)
        except Oops as e:
            out["unread"].append("size %s: %s" % (k, e))
    good = []
    for pid in b.order:
        try:
            b.box(pid)
            good.append(pid)
        except Oops as e:
            out["unread"].append("%s: %s" % (b.name(pid), e))
    for c in as_list(data.get("checks")):
        c = c if isinstance(c, dict) else {"test": c}
        say = str(c.get("say") or c.get("test"))
        why = "\nWhy it matters: %s" % c["why"] if c.get("why") else ""
        try:
            ok, shown, _, _ = b.test(c.get("test"))
            deps = b.matters(c["test"])
            bad, n = 0, 0
            for t in tries(b, deps):
                n += 1
                bad += not Build(data, t).test(c["test"])[0]
            if n and 0 < bad < n or (n and ok and bad) or (n and not ok and bad < n):
                open_ = [k for k in sorted(deps) if b.rng(k)]
                line = "%s: true for some of the open range, not all. Rests on %s." % (say, ", ".join(b.label(k) for k in open_))
                if len(open_) == 1:
                    k, (yes, no) = open_[0], b.rng(open_[0])
                    works = lambda v: Build(data, {k: v}).test(c["test"])[0]
                    if works(no):
                        yes, no = no, yes
                    if not works(no):
                        end = yes
                        for _ in range(40):
                            mid = (yes + no) / 2
                            yes, no = (mid, no) if works(mid) else (yes, mid)
                        line += " It works from %s to %s %s." % (num(min(end, yes)), num(max(end, yes)), b.units)
                out["depends"].append(line + why)
            elif not ok:
                line = "%s: no. It is %s %s." % (say, shown, b.units)
                if full:
                    line += "%s\nThe sum: %s, which is %s\n%s" % (why or "\nWhy it matters: not said yet.", c["test"], sums(b, c["test"]),
                                                              fixes(b, deps, lambda n: n.test(c["test"])[0], key_of(line)))
                out["problem"].append(line)
            elif b.soft(deps) and all(b.rng(k) for k in b.soft(deps)):
                out["ok"].append("%s: yes, at both ends of the range for %s." % (say, ", ".join(b.label(k) for k in b.soft(deps))))
            elif b.soft(deps):
                out["guess"].append("%s: yes (it is %s), but that rests on %s." % (
                    say, shown, ", ".join("%s (%s)" % (b.label(k), b.raw[k]["from"]) for k in b.soft(deps))))
            else:
                out["ok"].append("%s: yes. It is %s." % (say, shown))
        except Oops as e:
            out["unread"].append("check \"%s\": %s" % (say, e))
    tiny = 0.05 / MM[b.units]
    near = {p: set() for p in good}
    for p, q in itertools.combinations(good, 2):
        bp, bq = b.box(p)[0], b.box(q)[0]
        lap = [min(x[1], y[1]) - max(x[0], y[0]) for x, y in zip(bp, bq)]
        if min(lap) >= -tiny:
            near[p].add(q)
            near[q].add(p)
        if min(lap) > tiny and q not in as_list(b.parts[p].get("into")) and p not in as_list(b.parts[q].get("into")):
            boxy = all(b.parts[x].get("shape", "box") == "box" for x in (p, q))
            line = "%s and %s take up the same space, %s %s deep%s." % (
                b.name(p), b.name(q), num(min(lap)), b.units, "" if boxy else " at the corners of their outlines. Look at the picture")
            if boxy and full:
                side = lap.index(min(lap))
                clear = lambda n: any(min(x[1], y[1]) - max(x[0], y[0]) <= tiny for x, y in zip(n.box(p)[0], n.box(q)[0]))
                line += "\nWhy it matters: two solid parts can't be in one place. If one slots into the other, say so with \"into\".\nThe sum: %s runs %s to %s and %s runs %s to %s, %s\n%s" % (
                    b.name(p), num(bp[side][0]), num(bp[side][1]), b.name(q), num(bq[side][0]), num(bq[side][1]),
                    ("left to right", "front to back", "bottom to top")[side], fixes(b, b.box(p)[1] | b.box(q)[1], clear, key_of(line)))
            out["problem" if boxy else "look"].append(line)
    thick = {}
    for p in good:
        thick.setdefault(round(min(q[1] - q[0] for q in b.box(p)[0]), 3), b.name(p))
    for p, q in itertools.combinations(good, 2):
        if any(b.parts[x].get("shape", "box") != "box" for x in (p, q)):
            continue
        bp, bq = b.box(p)[0], b.box(q)[0]
        lap = [min(x[1], y[1]) - max(x[0], y[0]) for x, y in zip(bp, bq)]
        side = lap.index(min(lap))
        same = [n for t, n in thick.items() if lap[side] < -tiny and abs(t + lap[side]) <= tiny]
        if not same or sorted(lap)[1] <= tiny:
            continue
        hole = [(max(x[0], y[0]), min(x[1], y[1])) for x, y in zip(bp, bq)]
        hole[side] = hole[side][::-1]
        if any(all(min(x[1], h[1]) - max(x[0], h[0]) > tiny for x, h in zip(b.box(o)[0], hole)) for o in good if o not in (p, q)):
            continue
        out["look"].append("There is a gap of %s %s between %s and %s, exactly the thickness of the %s. Is it meant, or was one thickness counted twice or left out? Set one part from the other’s edge to close it." % (
            num(-lap[side]), b.units, b.name(p), b.name(q), same[0]))
    seen_ = set()
    for p in good:
        if p in seen_:
            continue
        group, todo = {p}, [p]
        while todo:
            for q in near[todo.pop()] - group:
                group.add(q)
                todo.append(q)
        seen_ |= group
        if min(b.box(q)[0][2][0] for q in group) > tiny and not any(b.parts[q].get("held_by") for q in group):
            names = [b.name(q) for q in b.order if q in group]
            out["ask"].append("%s %s in the air: nothing in the file reaches the ground or holds %s. What holds %s, and what is that fixed to?" % (
                " and ".join(names) if len(names) < 3 else "%s and %d parts joined to it" % (names[0], len(names) - 1),
                "hangs" if len(names) == 1 else "hang", *(["it"] * 2 if len(names) == 1 else ["them"] * 2)))
    miss = needed(b)
    if miss:
        out["ask"].append("Needed, but not drawn or sized: %s." % "; ".join(miss))
    mine = ["%s (%s)" % (b.label(k), value(b, k)) for k, s in b.raw.items() if s["from"] == "suggested"]
    if mine:
        out["ask"].append("Claude suggested these and the maker hasn’t confirmed them: %s." % ", ".join(mine))
    for k, s in b.raw.items():
        if s["from"] == "undecided":
            miss = [w for w, f in (("how to settle it", "how"), ("who decides", "who"), ("a likely range", "range")) if not s.get(f)]
            out["ask"].append("%s is not decided%s%s" % (
                b.label(k), ". To settle it: %s" % s["how"] if s.get("how") else "", ". Missing: %s." % ", ".join(miss) if miss else "."))
        elif s["from"] == "not said":
            out["ask"].append("%s: where did %s come from? Measured, printed, chosen or a guess?" % (b.label(k), s.get("v")))
        elif s["from"] == "printed" and not s.get("why"):
            out["ask"].append("%s is marked printed. Where is it printed?" % b.label(k))
        r = b.rng(k)
        if r and isinstance(s.get("v"), (int, float)) and not r[0] <= s["v"] <= r[1]:
            out["problem"].append("%s is %s, outside its own range of %s to %s." % (b.label(k), num(s["v"]), num(r[0]), num(r[1])))
    bare = [b.label(k) for k in b.raw if not recheck(b, k)[1]]
    if bare and str(data.get("depth")) != "sketch":
        out["look"].append("Nobody else could re-check these, because the file doesn’t say how: %s." % ", ".join(bare))
    stops, seen, roles = as_list(data.get("walk")), set(), set()
    for i, s in enumerate(stops, 1):
        roles.add(s.get("role"))
        for pid in as_list(s.get("look")):
            if pid in b.parts:
                seen.add(pid)
            else:
                out["unread"].append('stop %d looks at "%s", which is not a part.' % (i, pid))
        for k in as_list(s.get("sizes")):
            if k not in b.raw:
                out["unread"].append('stop %d names "%s", which is not a size.' % (i, k))
        if not s.get("ask"):
            out["look"].append("Stop %d asks nothing. What could go wrong there?" % i)
        if not s.get("sizes"):
            out["look"].append("Stop %d names no size. Which number does that person rely on?" % i)
        if s.get("found") in ("problem", "open"):
            out["ask"].append("Stop %d (%s): %s" % (i, s.get("do", ""), s.get("note") or "marked %s" % s["found"]))
    if stops and str(data.get("depth")) != "sketch":
        for r, who in ROLES:
            if r not in roles:
                out["look"].append("Nobody walks as %s." % who)
        left = [b.name(p) for p in b.order if p not in seen]
        if left:
            out["look"].append("No stop looks at: %s." % ", ".join(left))
    return b, out


HEADS = [("problem", "PROBLEM", "These do not work as written"),
         ("unread", "COULD NOT READ", "Fix these lines; nothing below covers them"),
         ("depends", "DEPENDS", "True or false depending on something still open"),
         ("guess", "RESTS ON A GUESS", "True only if the guess is right"),
         ("ask", "ASK", "Still open"),
         ("look", "LOOK", "Worth a look; may be fine"),
         ("ok", "FITS", "Compared, and it works on paper")]


def recheck(b, k):
    """(how anyone can check this size again, whether the file really says)"""
    s = b.raw[k]
    if s.get("how"):
        return str(s["how"]), True
    if isinstance(s.get("v"), str):
        return "%s = %s" % (s["v"], sums(b, s["v"])), True
    why = str(s.get("why") or "")
    if s["from"] == "measured":
        return ("Measure it again: " + why if why else "not said"), bool(why)
    if s["from"] == "printed":
        return ("Read it again: " + why if why else "not said"), bool(why)
    if s["from"] in ("chosen", "suggested"):
        return ("A choice, so ask if the reason still holds" if why else "not said"), bool(why)
    return "not said", False


def mark(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:6]


def report(data):
    b, out = check(data)
    raw, data = data, b.data
    lines = ["%s, version %s (%s)" % (data.get("title", "Untitled"), data.get("version", "1"), mark(raw))]
    for key, head, what in HEADS:
        if key == "depends":
            load_on = sorted(((sum(map(len, rests(b, k))), k) for k in b.raw if b.raw[k]["from"] in SOFT), key=lambda x: -x[0])
            for i, (n, k) in enumerate([x for x in load_on if x[0]][:2]):
                sz, pt, ch = rests(b, k)
                n = [counted(len(x), w) for x, w in ((sz, "size"), (pt, "part"), (ch, "check")) if x]
                lines.append("%s%s (%s) decides %s." % ("\nSETTLE FIRST. The unsure sizes that most rests on:\n- " if not i else "- ", b.label(k), b.raw[k]["from"],
                                                      n[0] if len(n) == 1 else ", ".join(n[:-1]) + " and " + n[-1]))
            for k in [k for n, k in load_on if not n]:
                lines.append("- Nothing drawn or checked uses %s (%s) yet, so changing it would not show up here." % (b.label(k), b.raw[k]["from"]))
        if out[key]:
            lines.append("\n%s (%d). %s:" % (head, len(out[key]), what))
            lines += ["- " + x.replace("\n", "\n    ") for x in out[key]]
    if not as_list(data.get("checks")):
        lines.append("\nNo fit checks are written yet, so nothing was compared but overlaps.")
    lines.append("\nNot covered: strength, safety, rules and codes, joints, movement, and any size not in the file.")
    bad, left = len(out["problem"]) + len(out["unread"]), len(out["ask"]) + len(out["depends"]) + len(out["guess"])
    lines.append("\nWhen you tell the maker: %s and %s. %s" % (
        counted(bad, "problem"), counted(left, "open question"),
        "Name them. Don’t say it all fits or that there are no clashes." if bad or left else
        "But no fit checks are written, so don’t say it fits." if not as_list(data.get("checks")) else "Say it fits on paper, by the checks written here."))
    if any(s["from"] in SOFT for s in b.raw.values()):
        lines.append("Say which sizes are still guesses.")
    return "\n".join(lines)


# ---------------------------------------------------------------- drawing

E = lambda s: html.escape(str(s), quote=True)
CSS = """:root{--ink:#1d2733;--soft:#5a6673;--line:#cfd6dd;--paper:#fff;--bg:#eef1f4;--open:#a34700;--openbg:#fff1e3;--go:#1f5fae;--bad:#a3222b;--ok:#22703f}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
h1{font-size:1.35rem;margin:0;line-height:1.25}h2{font-size:1.02rem;margin:1.4rem 0 .4rem}p{margin:.35rem 0}.soft{color:var(--soft)}.open{color:var(--open)}
table{border-collapse:collapse;width:100%;font-size:.92rem}td,th{text-align:left;vertical-align:top;padding:.35rem .6rem .35rem 0;border-bottom:1px solid var(--line)}th{font-weight:600}"""


def colour(p, i):
    c = str(p.get("color") or "")
    m = str(p.get("material") or "").lower()
    for words, tint in ((("ply", "wood", "oak", "pine", "timber", "card", "bamboo"), "#cfb184"), (("steel", "alumin", "metal", "iron"), "#aab4bd"),
                        (("glass", "acrylic", "clear"), "#8fb8c9"), (("concrete", "stone", "brick"), "#b3b0a8"), (("fabric", "foam", "felt"), "#c3a3a0")):
        if any(w in m for w in words):
            m = tint
            break
    return c if re.fullmatch(r"#[0-9a-fA-F]{6}", c) else m if m.startswith("#") and len(m) == 7 else ["#c2c8ce", "#b9c4b0", "#cdbfae", "#b7bfd0"][i % 4]


def unsure(b, pid):
    b.box(pid)
    return b.soft(set().union(*[big for _, big in b.why[pid]]))


def overall(b, good, ax):
    """Does the overall size in this direction change when an unsure size does?"""
    def span(q):
        bx = [q.box(p)[0][ax] for p in good]
        return max(x[1] for x in bx) - min(x[0] for x in bx)
    for k in b.soft(set().union(*[b.box(p)[1] for p in good])):
        try:
            if any(abs(span(Build(b.data, {**b.trial, k: v})) - span(b)) > 1e-6 for v in b.other_values(k)):
                return True
        except Oops:
            return True
    return False


def views(b, good):
    """Front, right side and top as one SVG, all at the same scale."""
    lo = [min(b.box(p)[0][i][0] for p in good) for i in range(3)]
    hi = [max(b.box(p)[0][i][1] for p in good) for i in range(3)]
    W, D, H = [h - l for h, l in zip(hi, lo)]
    dims = {"front": [], "side": [], "top": []}
    axis = {"front": (0, 2), "side": (1, 2), "top": (0, 1)}
    notes, loose_all = [], [overall(b, good, i) for i in range(3)]
    for k, s in b.raw.items():
        if not s.get("show"):
            continue
        m = re.fullmatch(r"\s*(front|side|top)\s*:\s*(.+?)\s+to\s+(.+?)\s*", str(s["show"]))
        try:
            if not m:
                raise Oops('write it as "front: part.left to part.right"')
            side = re.search(r"\.(left|right|front|back|bottom|top)\b", m[2] + " " + m[3])
            if not side:
                raise Oops("name the sides it runs between")
            ax = SIDES.index(side[1]) // 2
            if ax not in axis[m[1]]:
                raise Oops("that direction can't be seen in the %s view" % m[1])
            dims[m[1]].append((ax, b.ev(m[2])[0], b.ev(m[3])[0], k))
        except Oops as e:
            notes.append("%s is not drawn: %s." % (b.label(k), e))
    hlanes = {v: 1 + sum(d[0] == axis[v][0] for d in dims[v]) for v in dims}
    vlanes = {v: 1 + sum(d[0] == axis[v][1] for d in dims[v]) for v in dims}
    lane, gap = 30, 46
    scale = min(620 / (W + D), 560 / (H + D), 420 / max(W, 1e-9), 420 / max(H, 1e-9))
    ox = {"front": vlanes["front"] * lane + 12}
    ox["top"] = max(ox["front"], vlanes["top"] * lane + 12)
    ox["front"] = ox["top"]
    ox["side"] = ox["front"] + W * scale + gap + vlanes["side"] * lane
    oy = {"front": 26, "side": 26}
    oy["top"] = 26 + H * scale + max(hlanes["front"], hlanes["side"]) * lane + gap
    width = max(ox["side"] + max(D * scale, 215), ox["top"] + max(W * scale, 240)) + 16
    height = oy["top"] + D * scale + hlanes["top"] * lane + 14
    s = ['<svg style="max-width:%.0fpx;min-width:%.0fpx" viewBox="0 0 %.0f %.0f" role="img" aria-label="Front, side and top views at one scale. The tables below give the same sizes as text." xmlns="http://www.w3.org/2000/svg">' % (width * 1.25, width * .92, width, height)]
    s.append('<defs><marker id="a" viewBox="0 0 8 8" refX="8" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1L8 4L0 7z" fill="#1d2733"/></marker></defs>')
    title = {"front": "Front", "side": "Right side (front is at the left)", "top": "From above (front is at the bottom)"}
    place = {"front": lambda bx: (bx[0], bx[2], -bx[1][0]), "side": lambda bx: (bx[1], bx[2], bx[0][1]), "top": lambda bx: (bx[0], bx[1], bx[2][1])}
    for v in ("front", "side", "top"):
        a, c = axis[v]
        X = lambda q: ox[v] + (q - lo[a]) * scale
        Y = lambda q: oy[v] + (hi[c] - q) * scale
        off = [p for p in as_list((b.data.get("open_up") or {}).get(v)) if p in b.parts]
        extra = " without " + ", ".join(b.name(p) for p in off) if off else ""
        s.append('<text x="%.1f" y="%.1f" font-size="13" font-weight="600" fill="#1d2733">%s</text>' % (ox[v], oy[v] - 9, (title[v].split(" (")[0] + E(extra)) if off else title[v]))
        spots, balloons = [], []
        for pid in sorted((p for p in good if p not in off), key=lambda q: place[v](b.box(q)[0])[2]):
            p = b.parts[pid]
            h, z, _ = place[v](b.box(pid)[0])
            x, y, w, t = X(h[0]), Y(z[1]), (h[1] - h[0]) * scale, (z[1] - z[0]) * scale
            odd = unsure(b, pid)
            st = 'fill="%s" fill-opacity="%s" stroke="%s" stroke-width="1.3"%s' % (
                colour(p, b.order.index(pid)), ".3" if p.get("clear") else "1", "#a34700" if odd else "#1d2733", ' stroke-dasharray="6 4"' if odd else "")
            sh = p.get("shape", "box")
            around = {"x": "side", "y": "front", "z": "top"}[p.get("axis", "z") if p.get("axis", "z") in "xyz" else "z"]
            if sh == "ball" or (sh in ("cylinder", "cone") and around == v):
                s.append('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" %s/>' % (x + w / 2, y + t / 2, w / 2, t / 2, st))
            elif sh == "cone":
                s.append('<path d="M%.1f %.1fL%.1f %.1fL%.1f %.1fz" %s/>' % (x, y + t, x + w / 2, y, x + w, y + t, st))
            else:
                s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" %s/>' % (x, y, max(w, .8), max(t, .8), st))
            spots.append((b.order.index(pid) + 1, x, y, w, t))
        for at, (n, x, y, w, t) in enumerate(spots):
            over = [q for q in spots[at + 1:] if not b.parts[b.order[q[0] - 1]].get("clear")]
            for fx, fy in ((.5, .5), (.5, .22), (.5, .78), (.2, .5), (.8, .5), (.2, .2), (.8, .8), (.5, .03), (.5, .97), (.03, .5), (.97, .5)):
                cx, cy = x + w * fx, y + t * fy
                if not any(q[1] <= cx <= q[1] + q[3] and q[2] <= cy <= q[2] + q[4] for q in over) and all((cx - bx) ** 2 + (cy - by) ** 2 > 380 for bx, by in balloons):
                    balloons.append((cx, cy))
                    s.append('<circle cx="%.1f" cy="%.1f" r="9" fill="#fff" stroke="#1d2733"/><text x="%.1f" y="%.1f" font-size="11" text-anchor="middle" fill="#1d2733">%d</text>' % (cx, cy, cx, cy + 4, n))
                    break
        n = {a: 0, c: 0}
        whole = [w for w in ((a, lo[a], hi[a], None), (c, lo[c], hi[c], None)) if not any(d[0] == w[0] and abs(abs(d[2] - d[1]) - w[2] + w[1]) < 1e-6 for d in dims[v])]
        for ax, q0, q1, k in dims[v] + whole:
            n[ax] += 1
            q0, q1 = min(q0, q1), max(q0, q1)
            loose = b.soft(b.size(k)[1]) if k else loose_all[ax]
            col = "#a34700" if loose else "#1d2733"
            txt = num(q1 - q0) + ("?" if col == "#a34700" else "")
            if ax == a:
                y = oy[v] + (hi[c] - lo[c]) * scale + n[ax] * lane - 6
                x0, x1 = X(q0), X(q1)
                s.append('<path d="M%.1f %.1fV%.1fM%.1f %.1fV%.1f" stroke="#8c97a3" stroke-width=".7"/>' % (x0, y - 14, y + 4, x1, y - 14, y + 4))
                s.append('<path d="M%.1f %.1fH%.1f" stroke="%s" marker-start="url(#a)" marker-end="url(#a)"/>' % (x0, y, x1, col))
                s.append('<text x="%.1f" y="%.1f" font-size="12" text-anchor="middle" fill="%s">%s</text>' % ((x0 + x1) / 2, y - 4, col, txt))
            else:
                x = ox[v] - n[ax] * lane + 8
                y0, y1 = Y(q1), Y(q0)
                s.append('<path d="M%.1f %.1fH%.1fM%.1f %.1fH%.1f" stroke="#8c97a3" stroke-width=".7"/>' % (x - 4, y0, x + 14, x - 4, y1, x + 14))
                s.append('<path d="M%.1f %.1fV%.1f" stroke="%s" marker-start="url(#a)" marker-end="url(#a)"/>' % (x, y0, y1, col))
                s.append('<text transform="translate(%.1f %.1f) rotate(-90)" font-size="12" text-anchor="middle" fill="%s">%s</text>' % (x - 4, (y0 + y1) / 2, col, txt))
    s.append("</svg>")
    return "".join(s), notes


def value(b, k):
    try:
        v = (num(b.size(k)[0]) + " " + str(b.raw[k].get("unit", b.units))).strip()
    except Oops:
        return "?"
    r = b.rng(k)
    if b.raw[k].get("v") is None and r:
        return "%s to %s %s, drawn at %s" % (num(r[0]), num(r[1]), b.units, num((r[0] + r[1]) / 2))
    return v


def draw(data):
    raw = data
    b, out = check(data)
    data = b.data
    good = [p for p in b.order if p in b.boxes]
    svg, notes = views(b, good) if good else ("<p>No parts could be drawn.</p>", [])
    t = data.get("title", "Untitled")
    h = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s: drawing</title><style>%s' % (E(t), CSS)]
    h.append("main{max-width:1000px;margin:0 auto;background:var(--paper);padding:1.2rem 1.4rem 2rem}svg{width:100%;height:auto;margin-top:1rem}.scroll{overflow-x:auto}@media print{body{background:#fff}main{max-width:none;padding:0}h2{break-after:avoid}tr{break-inside:avoid}}</style><main>")
    h.append("<h1>%s</h1><p>%s</p>" % (E(t), E(data.get("for", ""))))
    h.append('<p class="soft">Version %s. All sizes in %s. Drawn to one scale, but use the numbers and don’t measure the picture. Orange and dashed means it rests on a guess or something undecided. Drawn with AI. No qualified person has checked it.</p>' % (E(data.get("version", "1")), {"in": "inches", "ft": "feet"}.get(b.units, b.units)))
    h.append('<div class="scroll">%s</div>' % svg)
    bad = [("Fix first", out["problem"] + out["unread"] + notes), ("Still open", [x for x in out["ask"] if not x.startswith("Needed, but")] + out["depends"] + out["guess"])]
    for head, items in bad:
        if items:
            h.append("<h2>%s</h2><ul>%s</ul>" % (head, "".join("<li>%s</li>" % E(x).replace("\n", "<br>") for x in items)))
    h.append('<h2>Parts</h2><div class="scroll"><table><tr><th>No.</th><th>Part</th><th>Width × depth × height</th><th>Left edge</th><th>Front edge</th><th>Underside</th><th>Top</th><th>Material</th><th>How you get it</th></tr>')
    x0, y0 = [min([b.box(p)[0][i][0] for p in good] or [0]) for i in (0, 1)]
    for p in good:
        bx = b.box(p)[0]
        h.append("<tr><td>%d</td><td>%s</td><td%s>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            b.order.index(p) + 1, E(b.name(p)), ' class="open"' if unsure(b, p) else "", " × ".join(num(q[1] - q[0]) for q in bx),
            num(bx[0][0] - x0), num(bx[1][0] - y0), num(bx[2][0]), num(bx[2][1]),
            E(b.parts[p].get("material", "not said")), E(GET.get(str(b.parts[p].get("get", "make")), b.parts[p].get("get")))))
    h.append('</table></div><p class="soft">Left edges are measured from the leftmost point of the whole thing, front edges from its frontmost point, undersides and tops from the ground. Copy a cutting list from this table.</p>')
    if needed(b):
        h.append("<h2>Needed, but not drawn or sized</h2><ul>%s</ul>" % "".join("<li>%s</li>" % E(x) for x in needed(b)))
    h.append('<h2>Sizes, and how sure each one is</h2><div class="scroll"><table><tr><th>Size</th><th>Value</th><th>How sure</th><th>Why this value</th><th>How to check it again</th></tr>')
    for k, s in b.raw.items():
        h.append("<tr><td>%s</td><td>%s</td><td%s>%s</td><td>%s</td><td>%s</td></tr>" % (
            E(b.label(k)), E(value(b, k)), ' class="open"' if s["from"] in SOFT + ("suggested",) else "", E(SOURCES[s["from"]]),
            E(s.get("why") or ("" if isinstance(s.get("v"), str) else "not said")), E(recheck(b, k)[0])))
    h.append("</table></div>")
    if as_list(data.get("checks")):
        h.append('<h2>What was compared</h2><div class="scroll"><table><tr><th>Check</th><th>Result</th><th>The sum, with this version’s numbers</th><th>Why it matters</th></tr>')
        state = {key_of(x): (w, soft) for key, w, soft in (("ok", "yes", 0), ("guess", "yes, if the guess is right", 1), ("depends", "sometimes", 1), ("problem", "no", 1)) for x in out[key]}
        for c in as_list(data["checks"]):
            c = c if isinstance(c, dict) else {"test": c}
            w, soft = state.get(key_of(str(c.get("say") or c.get("test"))), ("could not be read", 1))
            h.append("<tr><td>%s</td><td%s>%s</td><td>%s<br>%s</td><td>%s</td></tr>" % (
                E(c.get("say") or c.get("test")), ' class="open"' if soft else "", w, E(c.get("test")), E(sums(b, c.get("test"))), E(c.get("why") or "not said")))
        h.append("</table></div>")
    h.append('<h2>Check this yourself</h2><p>Not covered here: strength, safety, rules and codes, joints, movement, and any size not in the file. The sums above can be redone by hand. To redo all of it, save the text below as build.json and run <code>python3 build.py check build.json</code>. It should print the same mark, %s, which the walkthrough also carries.</p><details><summary>The file this was made from</summary><pre class="scroll">%s</pre></details></main></html>' % (mark(raw), E(json.dumps(raw, indent=1, ensure_ascii=False))))
    return "".join(h)


def walk(data):
    raw = data
    b, out = check(data)
    data = b.data
    good = [p for p in b.order if p in b.boxes]
    d = {"title": str(data.get("title", "Untitled")), "for": str(data.get("for", "")), "version": str(data.get("version", "1")),
         "units": b.units, "mm": MM[b.units], "mark": mark(raw), "parts": [], "stops": [], "problems": out["problem"] + out["unread"]}
    for p in good:
        q = b.parts[p]
        d["parts"].append({"id": p, "name": b.name(p), "box": [list(x) for x in b.box(p)[0]], "shape": q.get("shape", "box"),
                           "axis": q.get("axis", "z"), "color": colour(q, b.order.index(p)), "clear": bool(q.get("clear")),
                           "unsure": [b.label(k) for k in unsure(b, p)], "material": str(q.get("material", ""))})
    for i, s in enumerate(as_list(data.get("walk")), 1):
        st = {"who": str(s.get("who") or dict(ROLES).get(s.get("role"), "")), "do": str(s.get("do", "")), "ask": str(s.get("ask", "")),
              "from": str(s.get("from", "front right above")), "look": [p for p in as_list(s.get("look")) if p in b.boxes],
              "hide": [p for p in as_list(s.get("hide")) if p in b.boxes], "found": s.get("found", ""), "note": str(s.get("note", "")),
              "sizes": [{"name": b.label(k), "value": value(b, k), "sure": SOURCES[b.raw[k]["from"]], "soft": b.raw[k]["from"] in SOFT,
                         "why": str(b.raw[k].get("why") or ""), "again": recheck(b, k)[0]}
                        for k in as_list(s.get("sizes")) if k in b.raw], "turn": None, "move": {}, "person": None}
        try:
            t = s.get("turn")
            if t:
                st["turn"] = {"parts": as_list(t.get("part")), "axis": t.get("axis", "z"), "at": [b.ev(x)[0] for x in t["at"]], "deg": b.ev(t["deg"])[0]}
            for p, v in (s.get("move") or {}).items():
                st["move"][p] = [b.ev(x)[0] for x in v]
            m = s.get("person")
            if m:
                st["person"] = {"at": [b.ev(x)[0] for x in m["at"]], "tall": b.ev(m.get("tall", 1700 / MM[b.units]))[0]}
        except (Oops, KeyError, TypeError, AttributeError) as e:
            print("Stop %d: turn, move or person was left out (%s)." % (i, e))
        d["stops"].append(st)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "walk.html"), encoding="utf-8") as f:
        page = f.read()
    blob = json.dumps(d).replace("<", "\\u003c").replace("\u2028", " ").replace("\u2029", " ")
    return page.replace("/*CSS*/", CSS).replace("TITLE_HERE", E(d["title"])).replace("DATA_HERE", blob)


def match(data, text):
    """Lines such as: "case": about x -218..218, y 0..318, z 900..1340 mm   or   case 436 318 440"""
    b, _ = check(data)
    groups = {}
    for p in b.boxes:
        for g in {p, str(b.parts[p].get("group") or p)}:
            groups.setdefault(g, []).append(b.box(p)[0])
    mine = {g: [(min(x[i][0] for x in xs), max(x[i][1] for x in xs)) for i in range(3)] for g, xs in groups.items()}
    n = r"(-?\d+(?:\.\d+)?)"
    seen, bad, lines = set(), 0, []
    for line in text.splitlines():
        m = re.match(r'\s*"?([\w \-\[\]]+?)"?\s*:?\s*(?:about\s+)?x %s\.\.%s, y %s\.\.%s, z %s\.\.%s\s*(mm|cm|m|in|ft)?\b' % ((n,) * 6), line)
        s = None if m else re.match(r'\s*"?([A-Za-z][\w \-]*?)"?\s*[:,]?\s+%s[ x×,]+%s[ x×,]+%s\s*(mm|cm|m|in|ft)?\s*$' % ((n,) * 3), line)
        if not (m or s):
            continue
        g = (m or s)[1]
        if g not in mine:
            lines.append("- %s is there but not in this file." % g)
            continue
        seen.add(g)
        k = MM[(m or s).groups()[-1] or b.units] / MM[b.units]
        theirs = [float(x) * k for x in (m or s).groups()[1:-1]]
        if m:
            pairs = list(zip(("left", "right", "front", "back", "bottom", "top"), [v for ax in mine[g] for v in ax], theirs))
        else:
            pairs = list(zip(("width", "depth", "height"), [hi - lo for lo, hi in mine[g]], theirs))
        off = [(w, x, y) for w, x, y in pairs if abs(x - y) > 0.6 / MM[b.units]]
        bad += bool(off)
        lines.append("- %s: %s" % (g, "the same" if not off else "DIFFERENT. " + "; ".join("%s is %s here and %s there" % (w, num(x), num(y)) for w, x, y in off)))
    grouped = {p for p in b.boxes if str(b.parts[p].get("group")) in seen}
    left = [p for p in b.boxes if p not in seen and p not in grouped]
    head = "Compared %d with this file: %d different." % (len(seen), bad) if seen else "Nothing to compare: no line with a part's name and three sizes was found."
    return "\n".join([head] + lines + (["- Not compared: %s." % ", ".join(left)] if left and seen else []) +
                     ["This compares outside sizes only, not holes, curves or what is inside."])


def diff(old, new):
    a, b = Build(old), Build(new)
    changed, lines = set(), []

    def val(x, k):
        try:
            return num(x.size(k)[0])
        except Oops:
            return "?"
    for k in list(a.raw) + [k for k in b.raw if k not in a.raw]:
        if k not in b.raw:
            lines.append("- size %s was removed" % a.label(k))
        elif k not in a.raw:
            lines.append("- size %s is new: %s" % (b.label(k), val(b, k)))
            changed.add(k)
        elif val(a, k) != val(b, k) or a.raw[k]["from"] != b.raw[k]["from"]:
            lines.append("- %s: %s (%s) is now %s (%s)" % (b.label(k), val(a, k), a.raw[k]["from"], val(b, k), b.raw[k]["from"]))
            changed.add(k)
            hit = [("sizes", rests(b, k)[0]), ("parts", rests(b, k)[1]), ("checks", rests(b, k)[2])]
            told = "; ".join("%s: %s" % (w, ", ".join(x)) for w, x in hit if x)
            lines.append("    rests on it: %s" % (told or "nothing in this file. If something should, link it with a formula"))
    moved = set()
    for p in set(a.order) | set(b.order):
        try:
            if p not in a.parts or p not in b.parts:
                lines.append("- part %s was %s" % ((b if p in b.parts else a).name(p), "added" if p in b.parts else "removed"))
                moved.add(p)
            elif any(abs(x - y) > 1e-6 for q, r in zip(a.box(p)[0], b.box(p)[0]) for x, y in zip(q, r)):
                moved.add(p)
        except Oops:
            moved.add(p)
    if moved:
        lines.append("- moved or resized: %s" % ", ".join(sorted((b if p in b.parts else a).name(p) for p in moved)))
    again = ["stop %d (%s)" % (i, s.get("do", "")) for i, s in enumerate(as_list(new.get("walk")), 1)
             if set(as_list(s.get("sizes"))) & changed or set(as_list(s.get("look"))) & moved]
    if lines:
        lines.append("Walk again: %s." % (", ".join(again) or "no stop touches these"))
        lines.append("Make the drawing and the walkthrough again, and update any 3D model.")
    if lines and str(old.get("version", "1")) == str(new.get("version", "1")):
        lines.append("The version still says %s. Give the changed one a new number." % new.get("version", "1"))
    words = stale(old, new)
    if words:
        lines.append("Words that look out of date (fix them, or write the number as {size name} so it updates itself):")
        lines += ["    " + x for x in words]
    before, after = set(map(key_of, check(old, False)[1]["problem"])), set(map(key_of, check(new, False)[1]["problem"]))
    lines += ["New problem: " + x for x in sorted(after - before)] + ["No longer a problem: " + x for x in sorted(before - after)]
    return "\n".join(lines) or "Nothing changed in the sizes or parts."


def load(path):
    try:
        with open(path, encoding="utf-8-sig") as fh:
            d = json.load(fh)
        if not isinstance(d, dict):
            raise ValueError("it should start with {")
        return d
    except OSError as e:
        sys.exit("Could not open %s: %s" % (path, e.strerror))
    except ValueError as e:
        sys.exit("Could not read %s as JSON: %s" % (path, e))


def main(argv):
    if len(argv) < 2 or argv[0] not in ("check", "draw", "walk", "match", "diff"):
        print(__doc__)
        return 0 if not argv or argv[0] in ("-h", "--help", "help") else 2
    cmd, data = argv[0], load(argv[1])
    if cmd == "check":
        new = {}
        for a in argv[2:]:
            k, _, v = a.partition("=")
            try:
                new[k] = float(v)
            except ValueError:
                sys.exit('Write a size to try as name=number, not "%s".' % a)
            if k not in (data.get("sizes") or {}):
                sys.exit('There is no size called "%s" in this file.' % k)
        if new:
            data = with_sizes(data, new)
            print("Trying %s. The file itself is unchanged.\n" % ", ".join("%s = %s" % (k, num(v)) for k, v in new.items()))
        print(report(data))
    elif cmd in ("draw", "walk"):
        out = argv[2] if len(argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(argv[1])), {"draw": "drawing", "walk": "walkthrough"}[cmd] + ".html")
        page = draw(data) if cmd == "draw" else walk(data)
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(page)
        res = check(data)[1]
        print("Made %s (mark %s). %d problems, %d open. Look at it before you hand it over." % (out, mark(data), len(res["problem"]) + len(res["unread"]), len(res["ask"]) + len(res["depends"]) + len(res["guess"])))
    elif len(argv) < 3:
        sys.exit("%s needs a second file." % cmd)
    elif cmd == "match":
        with open(argv[2], encoding="utf-8", errors="replace") as fh:
            print(match(data, fh.read()))
    else:
        print(diff(data, load(argv[2])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
