"""Works out real sizes from a photo that has something of known size in it.

  python3 sizes.py photo.json

photo.json, with every point as [across, down] in pixels of the photo:
  {"photo": 3, "wide": 4000, "high": 3000, "off": 6,
   "known": {"thing": "letter paper", "corners": [[..],[..],[..],[..]]},
   "things": [{"name": "small drawer", "long": [[..],[..]], "wide": [[..],[..]], "up": 0}]}

known, one of:
  "corners": the four corners of a flat rectangle, in order round it, short side first. "thing" is in the list below, or give "mm": [short, long].
  "marks":   four or more points you can read, no three in a line, as [across, down, mm along, mm up]. A tape laid in an L: two marks on each arm.
  "line":    two marks on one ruler, [[..],[..]], with "mm": the distance between them. Weakest: right only beside the ruler, from straight above.
up:  how many mm above the ground those two points are, such as 30 for the top edge of a 30 mm box. For a round thing seen from above,
     half its thickness. [4, 14] when one end is higher than the other. Give it as "up_long" and so on where the sizes of one thing differ.
"lens": the photo's "focal length in 35 mm film", from its own data (EXIF tag 41989), such as 23. It makes "up" more exact. "off" is how many pixels a point may be out.
"""
import json, math, random, sys

THINGS = {"letter paper": (215.9, 279.4), "a4 paper": (210, 297), "us dollar bill": (66.3, 156), "playing card": (63.5, 88.9),
          "loyalty card": (54, 85.6), "cd case": (125, 142)}


def solve(A, b):
    n = len(b)
    M = [r[:] + [v] for r, v in zip(A, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i]))
        M[i], M[p] = M[p], M[i]
        if abs(M[i][i]) < 1e-12:
            raise ValueError("those points don't fix the ground. Three of them may be in a line")
        for r in range(n):
            if r != i:
                f = M[r][i] / M[i][i]
                M[r] = [a - f * c for a, c in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]


def ground(marks, s):
    """The view of the ground, from marks [px across, px down, mm, mm]: ground to photo, best fit."""
    L = max(max(abs(m[2]), abs(m[3])) for m in marks) or 1
    A, b = [], []
    for u, v, x, y in marks:
        u, v, x, y = u / s, v / s, x / L, y / L
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    T = [[sum(r[i] * r[j] for r in A) for j in range(8)] for i in range(8)]
    h = solve(T, [sum(r[i] * q for r, q in zip(A, b)) for i in range(8)]) + [1]
    return [[h[0] / L, h[1] / L, h[2]], [h[3] / L, h[4] / L, h[5]], [h[6] / L, h[7] / L, 1]]


def camera(H, s, w, h, lens=None):
    """Turns that view into a full camera, so points above the ground can be read too. Takes the photo's middle as the lens's middle."""
    cx, cy = w / 2 / s, h / 2 / s
    c = [[H[0][j] - cx * H[2][j], H[1][j] - cy * H[2][j], H[2][j]] for j in range(3)]
    a, b = c[0], c[1]
    d, e = a[2] * b[2], a[0] * b[0] + a[1] * b[1]
    f2 = -e / d if abs(d) > 1e-18 else 0
    if lens:
        f = lens / 43.27 * math.hypot(w, h) / s
    else:                                                # a phone's main lens, when the photo can't say
        f = math.sqrt(f2) if 0.25 < f2 < 1 else 0.7
    a, b, t = [[v[0] / f, v[1] / f, v[2]] for v in c]
    k = 2 / (math.hypot(*a) + math.hypot(*b))
    a, b, t = [[x * k for x in v] for v in (a, b, t)]
    if t[2] < 0:
        a, b, t = [[-x for x in v] for v in (a, b, t)]
    n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    if sum(n[i] * t[i] for i in range(3)) > 0:           # up is the side the camera is on
        n = [-x for x in n]
    return a, b, n, t, f, cx, cy, s


def where(cam, p, up):
    a, b, n, t, f, cx, cy, s = cam
    r = [(p[0] / s - cx) / f, (p[1] / s - cy) / f, 1]
    x, y, _ = solve([[a[i], b[i], -r[i]] for i in range(3)], [-(t[i] + up * n[i]) for i in range(3)])
    return x, y


def marks_of(k):
    if k.get("marks"):
        return [list(map(float, m)) for m in k["marks"]]
    if k.get("corners"):
        a, b = k.get("mm") or THINGS[k["thing"].lower()]
        return [[*map(float, p), x, y] for p, (x, y) in zip(k["corners"], ((0, 0), (a, 0), (a, b), (0, b)))]
    return None


def small(d):
    """A ruler on its own, or a card that is small in the photo, gives a scale but can't show how the photo leans."""
    c = d["known"].get("corners")
    return "line" in d["known"] or bool(c) and max(math.dist(c[0], c[1]), math.dist(c[1], c[2])) < .14 * max(d["wide"], d["high"])


def measure(d, k, pair, up):
    s = max(d["wide"], d["high"])
    if "line" in k:
        p, q = k["line"]
        return math.dist(*pair) * k["mm"] / math.dist(p, q)
    if small(d):
        c, (a, b) = k["corners"], k.get("mm") or THINGS[k["thing"].lower()]
        px = abs(sum(c[i][0] * c[(i + 1) % 4][1] - c[(i + 1) % 4][0] * c[i][1] for i in range(4))) / 2
        return math.dist(*pair) * math.sqrt(a * b / px)
    m = marks_of(k)
    c = camera(ground(m, s), s, d["wide"], d["high"], d.get("lens"))
    a, b = up if isinstance(up, list) else (up, up)
    return math.dist((*where(c, pair[0], a), a), (*where(c, pair[1], b), b))


def height(d):
    """How far the phone was from the ground, in mm."""
    s = max(d["wide"], d["high"])
    c = camera(ground(marks_of(d["known"]), s), s, d["wide"], d["high"], d.get("lens"))
    return abs(sum(c[2][i] * c[3][i] for i in range(3)))


def spread(d, pair, up, up_off=5, n=150):
    """The size, and how far off it could be if every point is out by about 'off' pixels and the height by about 5 mm."""
    r, k, off = random.Random(1), d["known"], d.get("off", 6)
    j = lambda p: [p[0] + r.gauss(0, off / 1.5), p[1] + r.gauss(0, off / 1.5), *p[2:]]
    best, got = measure(d, k, pair, up), []
    for _ in range(n):
        try:
            got.append(measure(d, {**k, **{w: [j(p) for p in k[w]] for w in ("corners", "marks", "line") if k.get(w)}}, [j(p) for p in pair], [u + r.gauss(0, up_off / 1.5) for u in up] if isinstance(up, list) else up + r.gauss(0, up_off / 1.5)))
        except ValueError:
            pass
    e = sorted(abs(x - best) for x in got)
    e = e[int(len(e) * .9)] if e else best
    return best, max(e, best * .02, 1) + (best * .1 if small(d) else 0)


def main(a):
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    d = json.load(open(a[0], encoding="utf-8"))
    for t in d["things"]:
        out = []
        for w in ("long", "wide", "high"):
            if w in t:
                v, e = spread(d, t[w], t.get("up_" + w, t.get("up", 0)))
                out.append("%s %d +/- %d" % (w, round(v), math.ceil(e)))
        print("%s: %s mm, scaled%s" % (t["name"], ", ".join(out), " ; photo %s" % d["photo"] if d.get("photo") else ""))
    print("Write these as 'scaled', never 'measured'. They hold for things lying on the same surface as the %s." % d["known"].get("thing", "marks"))
    if not small(d) and height(d) < 600:
        print("The phone was only about %d cm away, so 10 mm of height makes a thing look about %d%% bigger. Check each \"up\". A photo from "
              "higher up, zoomed in, would do better." % (round(height(d) / 10), round(1000 / (height(d) - 10))))
    if small(d):
        print("That reference is too small, or only one line, to show how the photo leans. 10% is added, and a slanted photo can be off by "
              "20% or more. A tape in an L, or a sheet of paper in the middle, does better.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
