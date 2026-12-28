"""The page the maker keeps: one illustrated PDF of the final version, for the bench or for a builder.

  python3 final.py project.txt steps.txt build.pdf inventory.txt ideas.json "The seesaw"
  python3 final.py project.txt steps.txt build.pdf                 without a mockup: parts are drawn as plain boxes
  Add --ledger ledger.md to either, and the last page shows what the project took: money, the maker's time and counted tokens.

Every picture, size and warning comes from those files, so nothing is drawn or typed again. You write only steps.txt:

  title: A tea timer for the kitchen counter
  say: Sand runs out, the seesaw tips and the tea bag lifts out.
  paper: letter                                        or A4
  need: two 40 mm screws, a rubber band, a drill       what the parts list doesn't show
  step base, post: Drill two holes up through the base. Screw the post on. Check: it doesn't wobble.
  step pivot: Lay the reel on the post and run the wire through it.
  step Tip it: Try it ten times beside an empty mug. Nine good ones is a pass.

A step names the parts it adds, as the project file names them, or the move it tries, and each gets its own picture.
howto.py has the rest of the format, and the cards for hand skills, which go at the end. It stops if the project file and the mockup disagree. Needs node, numpy, Pillow and reportlab.
"""
import io, json, math, os, re, shutil, subprocess, sys
from datetime import date
from xml.sax.saxutils import escape
import numpy as np
from PIL import Image, ImageFilter
import carry, energy, howto, ledger, level, mockup as mk

HERE = os.path.dirname(os.path.abspath(__file__))
num = mk.num
READ = """const M=require(process.argv[1]),m=M.readMap(require('fs').readFileSync(process.argv[2],'utf8')),S=M.judge(m).S;
console.log(JSON.stringify({pre:m.pre,items:[...m.items.values()].filter(i=>!m.gone.has(i.name)),bad:[...m.bad,...S.err],
sizes:S.sizes instanceof Map?Object.fromEntries(S.sizes):S.sizes,boxes:S.boxes.filter(b=>!m.gone.has(b.name)).map(b=>({name:b.name,box:b.box.map(q=>[q[0],q[1]])}))}))"""
INK, SOFT, RED, ACCENT = "#1b2126", "#5d666d", "#b3200e", {"bench": "#17594c", "gift": "#8a3f1f", "big": "#1f4b8f", "clear": "#1238d6"}
MADE = [(r"clear|glass|see.?through", "#bfe0e4"), (r"brass|gold", "#d3a94c"), (r"copper", "#c67a50"), (r"steel|iron|alumin|\btin\b|metal|zinc|chrome", "#b4bcc1"),
        (r"card|paper", "#cfa877"), (r"cork", "#c39a69"), (r"wood|ply|pine|oak|bamboo", "#d8ab78"), (r"rubber|tyre|tire", "#4a4e52"),
        (r"foam|felt|cloth|fabric|wool|cotton", "#8fa9a2"), (r"clay|ceramic|stone", "#c98468"), (r"plastic|acrylic|abs|nylon", "#dfe2dd")]


# ---- shapes, as triangles: the same ones the mockup page draws
def mesh(p, box=None):
    box = box or p["box"]
    lo, hi = np.array([b[0] for b in box], float), np.array([b[1] for b in box], float)
    c, h, T = (lo + hi) / 2, (hi - lo) / 2, []
    A = "xyz".index(p.get("axis") or "z")
    U, V = (A + 1) % 3, (A + 2) % 3

    def at(u, v, a):
        o = np.zeros(3)
        o[U], o[V], o[A] = c[U] + u * h[U], c[V] + v * h[V], c[A] + a * h[A]
        return o

    def four(a, b, d, e):
        T.extend(([a, b, d], [a, d, e]))

    def slab(l, r):
        for k in range(3):
            i, j = (k + 1) % 3, (k + 2) % 3
            for v in (l[k], r[k]):
                q = []
                for x, y in ((l[i], l[j]), (r[i], l[j]), (r[i], r[j]), (l[i], r[j])):
                    o = np.zeros(3)
                    o[k], o[i], o[j] = v, x, y
                    q.append(o)
                four(*q)

    def round_(out0, out1, hole=0.0, floor=None, N=48):
        w = [(math.cos(i / N * 2 * math.pi), math.sin(i / N * 2 * math.pi)) for i in range(N + 1)]
        q = lambda s, r, z: at(s[0] * r, s[1] * r, z)
        for s, e in zip(w, w[1:]):
            four(q(s, out0, -1), q(e, out0, -1), q(e, out1, 1), q(s, out1, 1))
            if hole:
                four(q(s, hole, -1), q(e, hole, -1), q(e, hole, 1), q(s, hole, 1))
            for z, r in ((-1, out0), (1, out1)):
                if r:
                    four(q(s, hole, z), q(e, hole, z), q(e, r, z), q(s, r, z))
            if floor is not None:
                T.append([at(0, 0, floor), q(s, hole, floor), q(e, hole, floor)])

    s = p.get("shape", "box")
    if s == "pieces":
        return np.concatenate([mesh({"shape": "box", **q}, [[lo[k] + q["at"][k] * 2 * h[k], lo[k] + (q["at"][k] + q["size"][k]) * 2 * h[k]] for k in range(3)]) for q in p["pieces"]])
    if s == "line" and len(p.get("path") or []) > 2:       # a slack string, piece by piece
        return np.concatenate([mesh({**p, "path": None, "ends": q}) for q in zip(p["path"], p["path"][1:])])
    if s == "line":
        a, b = (np.array(q, float) for q in (p.get("ends") or (p["from"], p["to"])))
        z = (b - a) / (np.linalg.norm(b - a) or 1)
        x = np.cross(z, [1, 0, 0] if abs(z[2]) > .9 else [0, 0, 1])
        x /= np.linalg.norm(x)
        y, r = np.cross(z, x), p.get("thick", 2) / 2
        w = [r * (x * math.cos(i * math.pi / 6) + y * math.sin(i * math.pi / 6)) for i in range(13)]
        for u, v in zip(w, w[1:]):
            four(a + u, a + v, b + v, b + u)
            T.extend(([a, a + u, a + v], [b, b + u, b + v]))
    elif s == "cylinder":
        round_(1, 1)
    elif s in ("tube", "ring"):
        round_(1, 1, 1 - min(.9, (p.get("wall") or (h[U] * .3 if s == "ring" else max(1.5, h[U] * .07))) / h[U]), -.96 if p.get("floor") else None)
    elif s == "cone":
        round_(1, p.get("top") or 0)
    elif s == "ball":
        N, M = 40, 20
        q = lambda i, j: (math.sin(j / M * math.pi) * math.cos(i / N * 2 * math.pi), math.sin(j / M * math.pi) * math.sin(i / N * 2 * math.pi), (-math.cos(j / M * math.pi)) * (2 if p.get("half") else 1) - (1 if p.get("half") else 0))
        for j in range(M // 2 if p.get("half") else 0, M):
            for i in range(N):
                four(*(at(*q(*k)) for k in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))))
    elif s == "gear":
        N = (p.get("teeth") or 18) * 4
        q = lambda i, r, z: at(math.cos(i / N * 2 * math.pi) * r, math.sin(i / N * 2 * math.pi) * r, z)
        R = lambda i: 1 if i % 4 < 2 else .84
        for i in range(N):
            four(q(i, R(i), -1), q(i + 1, R(i + 1), -1), q(i + 1, R(i + 1), 1), q(i, R(i), 1))
            four(q(i, .22, -1), q(i + 1, .22, -1), q(i + 1, .22, 1), q(i, .22, 1))
            for z in (-1, 1):
                four(q(i, .22, z), q(i + 1, .22, z), q(i + 1, R(i + 1), z), q(i, R(i), z))
    elif s in ("tray", "bracket"):
        w = p.get("wall") or 2
        gone = {"left": (0, 0), "right": (0, 1), "front": (1, 0), "back": (1, 1), "bottom": (2, 0), "top": (2, 1)}[p.get("open") or "top"]
        up = (0 if (p.get("axis") or "y") == "y" else 1, 1 if p.get("back") else 0)
        for f in range(3):
            for v in (0, 1):
                if (f, v) == gone if s == "tray" else (f, v) not in ((2, 0), up):
                    continue
                l, r = lo.copy(), hi.copy()
                if v:
                    l[f] = r[f] - w
                else:
                    r[f] = l[f] + w
                slab(l, r)
    else:
        slab(lo, hi)
    return np.array(T)


def tint(p, things):
    if re.fullmatch(r"#[0-9a-fA-F]{6}", p.get("color") or ""):
        c = p["color"]
    else:
        t = things.get((p.get("use") or "").lower())
        made = ((t and t["made"]) or p.get("made") or "").lower()
        c = next((q for r, q in MADE if re.search(r, made)), "#d3d6cf")
    return np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)])


class View:
    """A picture from one direction, with no perspective, so sizes along one line can be compared."""

    def __init__(self, x, things, turn=-32, tip=24):
        self.x, self.things = x, things
        t, u = math.radians(turn), math.radians(tip)
        self.right = np.array([math.cos(t), math.sin(t), 0])
        away = np.array([-math.sin(t) * math.cos(u), math.cos(t) * math.cos(u), -math.sin(u)])
        self.away, self.up = away, np.cross(self.right, away)

    def place(self, done):
        mk.string(self.x["parts"], self.x["moves"], done)
        still = [p["box"] for p in self.x["parts"] if p["shape"] == "box" and not (p.get("tied") or p.get("hangs") or p.get("tilt") or any(p["id"] in v["parts"] for v in self.x["moves"]))]
        for p in self.x["parts"]:
            if p.get("tied"):
                p["path"] = mk.rope(p, *p["ends"], still)
        out = {}
        for p in self.x["parts"]:
            T, m = mesh(p), np.array(mk.pose(p, self.x["moves"], done)) if p["shape"] != "line" or not p.get("ends") else np.eye(4)[:3]
            out[p["id"]] = T @ m[:, :3].T + m[:, 3]
        return out

    def draw(self, wide, high, done={}, only=None, fresh=None, fit=None, floor=True):
        """The picture, and where each part shows in it, as fractions of the width and height."""
        S = 2
        W, H = int(wide * S), int(high * S)
        P = {k: v for k, v in self.place(done).items() if only is None or k in only}
        every = np.concatenate([q.reshape(-1, 3) for q in (fit or P).values()])
        a, b = every @ self.right, every @ self.up
        k = min(W * .9 / max(np.ptp(a), 1), H * .88 / max(np.ptp(b), 1))
        ox, oy = W / 2 - k * (a.min() + a.max()) / 2, H / 2 + k * (b.min() + b.max()) / 2
        flat = lambda q: np.stack([ox + k * (q @ self.right), oy - k * (q @ self.up), q @ self.away], -1)
        deep, who, face = np.full((H, W), 1e9), np.full((H, W), -1, int), np.zeros((H, W, 3))
        light = np.array([-.35, -.55, .76])
        if not floor:                                   # straight-on views are lit from over your shoulder
            light = (-.75 * self.away + .55 * self.up - .35 * self.right)
        img = np.ones((H, W, 3))

        def fill(tri, hit):
            x0, y0 = np.maximum(np.floor(tri[:, :2].min(0)).astype(int), 0)
            x1, y1 = np.minimum(np.ceil(tri[:, :2].max(0)).astype(int) + 1, (W, H))
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
            d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if x1 <= x0 or y1 <= y0 or abs(d) < 1e-6:
                return
            X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
            u = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / d
            v = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / d
            hit(slice(y0, y1), slice(x0, x1), (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6), u * az + v * bz + (1 - u - v) * cz)

        if floor:                                       # a soft shadow on the table
            mask = np.zeros((H, W), bool)
            for q in P.values():
                g = q - q[..., 2:] * (light / light[2])
                for tri in flat(g):
                    fill(tri, lambda r, c, on, z: mask[r, c].__ior__(on))
            soft = Image.fromarray((mask * 255).astype("u1")).filter(ImageFilter.GaussianBlur(W / 130))
            img *= 1 - .2 * np.asarray(soft)[..., None] / 255
        ids = list(P)
        lay = {p["id"]: p for p in self.x["parts"]}
        thru = [i for i in ids if lay[i].get("clear")]
        for i in [q for q in ids if q not in thru]:
            self.solid(P[i], ids.index(i), flat, fill, deep, who, face)
        self.shade(img, who, face, deep, ids, lay, light, fresh, k)
        for i in thru:                                  # see-through things go over the rest
            d2, w2, f2, top = deep.copy(), np.full((H, W), -1, int), np.zeros((H, W, 3)), img.copy()
            self.solid(P[i], ids.index(i), flat, fill, d2, w2, f2)
            self.shade(top, w2, f2, d2, ids, lay, light, fresh, k)
            on = w2 >= 0
            img[on] = img[on] * .55 + top[on] * .45
            who[on & (who < 0)] = ids.index(i)
        spots = {}
        for n, i in enumerate(ids):
            yx = np.argwhere(who == n)
            if len(yx) > 12:
                y, x = yx[np.argmin(((yx - np.median(yx, 0)) ** 2).sum(1))]
                spots[i] = (x / W, y / H)
        self.scale, self.span = k / S, (a.min(), a.max(), b.min(), b.max())
        self.edge = lambda u, v: ((ox + k * u) / W, (oy - k * v) / H)
        return Image.fromarray((np.clip(img, 0, 1) * 255).astype("u1")).resize((W // S, H // S), Image.LANCZOS), spots

    def solid(self, T, n, flat, fill, deep, who, face):
        N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        N[N @ self.away > 0] *= -1                      # the side we see

        def one(tri, normal):
            def hit(r, c, on, z):
                on &= z < deep[r, c] - 1e-4
                deep[r, c][on], who[r, c][on], face[r, c][on] = z[on], n, normal
            fill(tri, hit)
        for tri, normal in zip(flat(T), N):
            one(tri, normal)

    def shade(self, img, who, face, deep, ids, lay, light, fresh, k):
        on = who >= 0
        for n, i in enumerate(ids):
            m = who == n
            c = tint(lay[i], self.things)
            if fresh is not None and i not in fresh:
                c = c * .25 + .7
            img[m] = np.clip(c * (.62 + .46 * np.clip(face[m] @ light, 0, 1))[:, None], 0, 1)
        line = np.zeros(on.shape, bool)                 # an ink line where the part, the face or the depth changes
        for ax in (0, 1):
            a, b = [slice(None)] * 2, [slice(None)] * 2
            a[ax], b[ax] = slice(1, None), slice(None, -1)
            a, b = tuple(a), tuple(b)
            line[a] |= (who[a] != who[b]) | (on[a] & on[b] & (((face[a] * face[b]).sum(-1) < .8) | (abs(deep[a] - deep[b]) > 14 / k + 1.5)))
        line = np.asarray(Image.fromarray((line * 255).astype("u1")).filter(ImageFilter.MaxFilter(3))) / 255
        img *= 1 - .72 * line[..., None]


# ---- the words
def fonts():
    from reportlab.pdfbase import pdfmetrics, ttfonts
    for a, b in (("LiberationSans-Regular", "LiberationSans-Bold"), ("DejaVuSans", "DejaVuSans-Bold")):
        for root in ("/usr/share/fonts/truetype/liberation", "/usr/share/fonts/truetype/dejavu"):
            if all(os.path.exists("%s/%s.ttf" % (root, q)) for q in (a, b)):
                pdfmetrics.registerFont(ttfonts.TTFont("T", "%s/%s.ttf" % (root, a)))
                pdfmetrics.registerFont(ttfonts.TTFont("TB", "%s/%s.ttf" % (root, b)))
                pdfmetrics.registerFontFamily("T", normal="T", bold="TB", italic="T", boldItalic="TB")
                return "T", "TB"
    return "Helvetica", "Helvetica-Bold"


def main(a):
    a, took = list(a), None
    if "--ledger" in a[:-1]:
        i = a.index("--ledger")
        took = a[i + 1]
        del a[i:i + 2]
    if len(a) not in (3, 6):
        print(__doc__)
        return 0
    try:
        from reportlab.lib.colors import HexColor, white
        from reportlab.lib.pagesizes import A4, letter
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.platypus import BaseDocTemplate, CondPageBreak, Flowable, Frame, KeepTogether, PageTemplate, Paragraph, Spacer, Table
    except ImportError:
        print("This needs reportlab: pip install reportlab")
        return 1
    r = subprocess.run(["node", "-e", READ, os.path.join(HERE, "map-core.js"), a[0]], capture_output=True, text=True)
    if r.returncode:
        print("The project file couldn't be read:\n" + r.stderr[-500:])
        return 1
    d, words = json.loads(r.stdout), howto.steps(open(a[1], encoding="utf-8").read())
    fix = ["the map can't use this line: " + b for b in d["bad"]]
    items, look, things = d["items"], "bench", {}
    if len(a) == 6:
        things, *_ = mk.inventory(open(a[3], encoding="utf-8").read())
        src = json.load(open(a[4], encoding="utf-8"))
        raw = next((q for q in src["ideas"] if q["name"].lower() == a[5].lower()), None)
        if not raw:
            print("No idea is called %s. There are: %s" % (a[5], ", ".join(q["name"] for q in src["ideas"])))
            return 1
        x, look = mk.idea(raw, things, {k.lower(): v for k, v in src.get("looks", {}).items()}), src.get("look", "bench")
        fix += carry.compare(x, things, a[0]) + x["wrong"]
    else:
        x = {"parts": [{"id": b["name"], "name": b["name"], "shape": "box", "box": b["box"], "size": [q[1] - q[0] for q in b["box"]], "mid": [sum(q) / 2 for q in b["box"]]} for b in d["boxes"]], "moves": [], "view": {}, "risk": "", "say": "", "flows": []}
    if not x["parts"]:
        print("There are no parts to draw. For something without parts, write the page yourself.")
        return 1
    names = {}
    for p in x["parts"]:
        names.setdefault(p["name"], []).append(p)
    todo, bad, _ = howto.plan(words, x)
    fix += bad
    if fix:
        print("\n".join("  FIX: " + w for w in dict.fromkeys(fix)) + "\nNo page made. Settle these first, so the page can't disagree with the files.")
        return 1

    reg, bold = fonts()
    accent = HexColor(ACCENT.get(look, ACCENT["bench"]))
    paper = A4 if words["paper"].lower() == "a4" else letter
    M = 42
    room = paper[0] - 2 * M
    st = lambda n, size, lead, **k: ParagraphStyle(n, fontName=k.pop("font", reg), fontSize=size, leading=lead, textColor=HexColor(k.pop("ink", INK)), **k)
    body, small, h1, h2 = st("b", 10, 14), st("s", 8.5, 11.5, ink=SOFT), st("h", 24, 28, font=bold), st("g", 13, 17, font=bold, spaceBefore=12, spaceAfter=5)
    T = lambda s, y=body: Paragraph(escape(s), y)
    B = lambda s, y=body: Paragraph(s, y)
    e = escape
    number = {n: i + 1 for i, n in enumerate(names)}
    kind = lambda k: [i for i in items if i["kind"] == k]
    title = words["title"] or next((l.split(":", 1)[1].strip() for l in open(a[0], encoding="utf-8") if l.startswith("thing:")), "The build")

    by = {p["id"]: p for p in x["parts"]}

    def way(f, done):
        """The points a flow goes through, with the moves this far along."""
        return [mk.put(mk.pose({**by[q["on"]], "tilt": None}, x["moves"], done), q["at"]) if q["on"] else q["at"] for q in f["path"]]

    def live(done):
        return [f for f in x["flows"] if energy.flowing(f, x["moves"], done)]

    class Card(Flowable):
        """One drawing from howto.py."""

        def __init__(self, prims, w):
            super().__init__()
            self.p, self.width, self.height = prims, w, w * howto.H / howto.W

        def draw(self):
            c, k = self.canv, self.width / howto.W
            c.saveState()
            c.scale(k, -k)
            c.translate(0, -howto.H)
            c.setLineJoin(1)
            c.setFillColor(HexColor(howto.PAPER))
            c.rect(0, 0, howto.W, howto.H, stroke=0, fill=1)
            for q in self.p:
                if q[0] == "t":
                    c.saveState()
                    c.translate(q[1], q[2])
                    c.scale(1, -1)
                    c.setFont(reg, q[4])
                    c.setFillColor(HexColor(q[5]))
                    (c.drawString if q[6] == "start" else c.drawCentredString)(0, 0, q[3])
                    c.restoreState()
                    continue
                fill, line, wide = (q[2], q[3], q[4]) if q[0] == "p" else (q[4], q[5], q[6])
                if fill:
                    c.setFillColor(HexColor(fill))
                if line:
                    c.setStrokeColor(HexColor(line))
                    c.setLineWidth(wide)
                if q[0] == "c":
                    c.circle(q[1], q[2], q[3], stroke=int(bool(line)), fill=int(bool(fill)))
                else:
                    t = c.beginPath()
                    t.moveTo(*q[1][0])
                    for z in q[1][1:]:
                        t.lineTo(*z)
                    if q[5]:
                        t.close()
                    c.drawPath(t, stroke=int(bool(line)), fill=int(bool(fill)))
            c.restoreState()

    class Picture(Flowable):
        """A picture with a numbered tag for each part, on thin lines, kept off the thing itself."""

        def __init__(self, view, w, h, tags=None, size=None, flows=(), **k):
            super().__init__()
            self.width, self.height = w, h
            self.gap = 34 if tags or size else 0
            self.img, self.spots = view.draw(int((w - 2 * self.gap) * 3), int((h - (18 if size else 0)) * 3), **k)
            self.tags, self.size, self.view = tags, size, view
            self.flows = [(f, [view.edge(np.array(q) @ view.right, np.array(q) @ view.up) for q in way(f, k.get("done", {}))]) for f in flows]
            if size:
                self.bar = [view.edge(view.span[0], view.span[2]), view.edge(view.span[1], view.span[3])]

        def draw(self):
            c, g = self.canv, self.gap
            foot = 18 if self.size else 0
            w, h = self.width - 2 * g, self.height - foot
            f = io.BytesIO()
            self.img.save(f, "JPEG", quality=90)
            f.seek(0)
            from reportlab.lib.utils import ImageReader
            c.drawImage(ImageReader(f), g, foot, w, h)
            if self.size:
                (l, lo), (r, hi) = self.bar
                l, r, lo, hi = g + l * w, g + r * w, foot + (1 - lo) * h, foot + (1 - hi) * h
                c.setStrokeColor(HexColor(SOFT))
                c.setFillColor(HexColor(INK))
                c.setLineWidth(.7)
                y, q = foot + 1, l - 10
                for s in ((l, y, r, y), (l, y - 4, l, y + 4), (r, y - 4, r, y + 4), (q, lo, q, hi), (q - 4, lo, q + 4, lo), (q - 4, hi, q + 4, hi)):
                    c.line(*s)
                c.setFont(bold, 9)
                c.drawCentredString((l + r) / 2, y - 12, self.size[0])
                c.saveState()
                c.translate(q - 6, (lo + hi) / 2)
                c.rotate(90)
                c.drawCentredString(0, 0, self.size[1])
                c.restoreState()
            for f, P in self.flows:
                P = [(g + u * w, foot + (1 - v) * h) for u, v in P]
                for wide, col in ((3.6, INK), (2, f["color"])):
                    c.setStrokeColor(HexColor(col))
                    c.setLineWidth(wide)
                    for p, q in zip(P, P[1:]):
                        c.line(*p, *q)
                long = [math.dist(p, q) for p, q in zip(P, P[1:])]
                n = max(1, min(9, int(sum(long) / 28)))
                for i in range(n):                      # arrowheads, evenly along the path
                    r, s = sum(long) * (i + (.8 if n == 1 else .5)) / n, 0
                    while s < len(long) - 1 and r > long[s]:
                        r, s = r - long[s], s + 1
                    if not long[s]:
                        continue
                    (ax, ay), (bx, by) = P[s], P[s + 1]
                    ux, uy = (bx - ax) / long[s], (by - ay) / long[s]
                    mx, my = ax + ux * r, ay + uy * r
                    t = c.beginPath()
                    t.moveTo(mx + ux * 6, my + uy * 6)
                    t.lineTo(mx - ux * 4 - uy * 5, my - uy * 4 + ux * 5)
                    t.lineTo(mx - ux * 4 + uy * 5, my - uy * 4 - ux * 5)
                    t.close()
                    c.setLineWidth(.8)
                    c.setStrokeColor(HexColor(INK))
                    c.setFillColor(HexColor(f["color"]))
                    c.drawPath(t, stroke=1, fill=1)
            if not self.tags:
                return
            sides = {0: [], 1: []}
            got = sorted(self.tags(self.spots).items(), key=lambda q: q[1][0])
            left = sum(q[1][0] <= .5 for q in got)
            left = min(max(left, len(got) - 11), 11) if len(got) > 11 else left      # a crowded side gives some to the other
            for i, (n, (u, v)) in enumerate(got):
                sides[int(i >= left)].append([(1 - v) * h + foot, n, g + u * w])
            for s, q in sides.items():
                q.sort(reverse=True)
                gap, at = min(26, h / max(len(q), 1)), self.height - 12
                for i, (y, n, px) in enumerate(q):
                    ty = max(min(y, at), foot + 12 + gap * (len(q) - 1 - i))
                    at, tx = ty - gap, self.width - 11 if s else 11
                    c.setStrokeColor(HexColor(INK))
                    c.setLineWidth(.6)
                    c.line(tx, ty, px, y)
                    c.setFillColor(HexColor(INK))
                    c.circle(px, y, 1.6, stroke=0, fill=1)
                    c.setFillColor(accent)
                    c.circle(tx, ty, 9.5, stroke=0, fill=1)
                    c.setFillColor(white)
                    c.setFont(bold, 10)
                    c.drawCentredString(tx, ty - 3.5, str(n))

    def tags(spots):
        got = {}
        for n, q in names.items():
            for p in q:
                if p["id"] in spots and number[n] not in got:
                    got[number[n]] = spots[p["id"]]
        return got

    def box(rows, line, width=room):
        return Table([[rows]], colWidths=[width], style=[("BOX", (0, 0), (-1, -1), 1.4, HexColor(line)), ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)])

    v = x["view"]
    main_view = View(x, things, v.get("turn", -32), v.get("tip", 24))
    own = [p for p in x["parts"] if not p.get("apart")]
    pts = np.concatenate([q.reshape(-1, 3) for i, q in main_view.place({}).items() if i in {p["id"] for p in own}])
    whole = [str(round(q)) for q in np.ptp(pts, 0)]
    story = [T(title, h1), Spacer(1, 4), T(words["say"] or x["say"]), Spacer(1, 6), Picture(main_view, room, 290, tags=tags)]
    story.append(B("<b>Overall:</b> %s mm wide, %s mm deep, %s mm high, without what stands beside it." % tuple(whole)))
    if len(a) == 6:
        x["steps"] = todo
        story.append(B("<b>How big a climb:</b> %s." % e(level.words(level.rate(x)))))
    about = lambda n: re.sub(r"^danger\s*\d*\s*", "", n, flags=re.I).strip().capitalize()
    danger = [("<b>%s:</b> " % e(about(i["name"])) if about(i["name"]) else "") + e(i["value"]) for i in kind("note") if re.match(r"danger\b", i["name"], re.I)]
    if danger:
        story += [Spacer(1, 9), box([T("Before you start", st("d", 11, 15, font=bold, ink=RED))] + [B(q) for q in danger], RED)]
    unsure = [i for i in kind("size") if i["from"] in ("guess", "suggested")]
    wide = lambda i: (i["range"][1] - i["range"][0]) / max(float(i["text"]), 1) if i.get("range") and re.fullmatch(r"[\d.]+", i["text"]) else 9
    more = len(unsure) - 9
    if unsure:
        unsure = sorted(unsure, key=wide, reverse=True)[:9]
        story += [Spacer(1, 9), box([T("Measure these before you cut or buy", st("m", 11, 15, font=bold)), B("; ".join("%s <b>%s mm</b>%s" % (e(i["name"]), e(i["text"]), " (%s to %s)" % tuple(map(num, i["range"])) if i.get("range") else "") for i in unsure)), T("Nobody has measured them yet. They are guesses, or worked out from a photo." + (" The least certain are listed here. There are %d more: see the parts list." % more if more > 0 else ""), small)], SOFT)]

    half = (room - 16) / 2
    tried = ["<b>%s:</b> %s%s" % (e(i["name"].capitalize()), e(i["value"]), " (%s)" % e(i["why"]) if i.get("why") else "") for i in kind("tried")]
    note = lambda w: [i["value"] for i in kind("note") if i["name"].lower().startswith(w)]
    still = ["<b>Most likely to go wrong:</b> " + e(q) for q in note("most likely to go wrong")] + ["<b>Try by hand first:</b> " + e(q) for q in note("hand try still to do")]
    proof = [T("What has been tried", h2)] + ([B(q) for q in tried] or [T("Nothing yet. This page is a plan.")]) + [B(q) for q in still]
    pics = []
    for i, m in enumerate(x["moves"][:4]):
        done = {j: 1 for j in range(i + 1) if not x["moves"][j].get("back") or j == i}
        pics.append([Picture(main_view, half - 8, 165, done=done, flows=live(done)), T("After “%s”" % m["name"], small)])
    beside = len(pics) % 2 and len(tried) < 7
    if beside:
        pics.append(proof)
    if pics:
        story.append(KeepTogether([T("What it does", h2), Table([pics[i:i + 2] + [""] * (2 - len(pics[i:i + 2])) for i in range(0, len(pics), 2)], colWidths=[room / 2] * 2, style=[("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)])]))
    if not beside:
        story.append(KeepTogether(proof))
    if x["flows"]:
        when = lambda f: "; ".join(w + " “%s”" % f[k] for k, w in (("after", "after"), ("during", "during"), ("until", "until")) if f[k]) or "all the time"
        story.append(KeepTogether([T("Where the energy goes", h2), T("The arrows show the path and the direction, not how much. For electricity they run from plus to minus.", small)] + [
            B("<font color='%s' size='13'>■</font> <b>%s</b> (%s). %s%s%s" % (f["color"], e(f["name"]), e(when(f)), e(f["say"]), " <b>From:</b> %s." % e(f["from"].rstrip(".")) if f["from"] else "", " <b>Held back by:</b> %s." % e(f["off"].rstrip(".")) if f["off"] else "")) for f in x["flows"]]))
    use = [q.strip().split(":", 1) for i in kind("note") if i["name"].lower() == "one full use" for q in i["value"].split(" | ")]
    if use:
        story.append(KeepTogether([T("One full use", h2)] + [B("<b>%s:</b> %s" % (e(q[0]), e(q[1].strip())) if len(q) > 1 else e(q[0])) for q in use]))

    def table(head, rows, widths):
        cell = lambda q, y=st("c", 9, 12): q if hasattr(q, "wrap") else B(q, y)
        return Table([[T(q, st("ch", 8.5, 11, font=bold, ink=SOFT)) for q in head]] + [[cell(q) for q in r] for r in rows], colWidths=[w * room for w in widths], repeatRows=1,
                     style=[("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), .5, HexColor("#c9ced2")), ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 5), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)])

    rows = []
    for n, q in names.items():
        p = q[0]
        t = things.get((p.get("use") or "").lower())
        size = "%s mm long" % num(p["size"][0]) if p["shape"] == "line" else "not known yet" if p.get("unknown") else " × ".join(map(num, p["size"])) + " mm"
        how = (t["size_from"] or "guess") if t and t["size"] else ""
        rows.append(["<b>%d</b>" % number[n], "<b>%s</b>" % e(n), str(len(q)), size + ("<br/><font color='%s'>%s</font>" % (SOFT, {"scaled": "from a photo, not measured", "guess": "a guess", "measured": "measured", "printed": "printed on it", "chosen": "chosen"}.get(how, how)) if how and p["shape"] != "line" else ""),
                     e(p.get("use") or p.get("get") or "") + (" (to buy or find)" if p.get("get") else "") + (", cut to size" if p.get("cut") else ""), e(". ".join(filter(None, [p.get("does"), p.get("held_by") and "Held by " + p["held_by"]])))])
    story += [CondPageBreak(min(330, 60 + 26 * len(rows))), T("Parts", h2), table(["", "Part", "How many", "Size, wide × deep × high", "Made from", "What it's for, and what holds it"], rows, [.05, .17, .1, .24, .2, .24]) if len(a) == 6 else table(["", "Part", "Size, wide × deep × high"], [[q[0], q[1], q[3]] for q in rows], [.08, .42, .5])]
    if words["need"]:
        story += [Spacer(1, 6), B("<b>You also need:</b> " + e(words["need"]))]

    ids = {p["id"] for p in own}
    flat = [Picture(View(x, things, t, 0), half, 160, size=(q, whole[2] + " mm"), only=ids, floor=False) for t, q in ((0, whole[0] + " mm"), (90, whole[1] + " mm"))]
    story.append(KeepTogether([T("From the front and from the right", h2), Table([flat, [T("Front", small), T("Right. The two pictures aren’t to one scale: go by the numbers.", small)]], colWidths=[half + 8] * 2, style=[("LEFTPADDING", (0, 0), (-1, -1), 0)])]))

    fit, cards, so_far = {k: q for k, q in main_view.place({}).items() if k in ids}, [], []
    for i, s in enumerate(todo):
        new, t = s["new"], s["text"]
        so_far += new
        text = [B("<font name='%s' size='13' color='%s'>%d</font>&nbsp;&nbsp;%s" % (bold, ACCENT.get(look, ACCENT["bench"]), i + 1, e(t)))]
        if new:
            now = {k: q for k, q in main_view.place({}).items() if k in so_far}
            big = lambda P: np.ptp(np.concatenate([q.reshape(-1, 3) for q in P.values()]), 0).max()
            space = now if big(fit) > 2.5 * big(now) else {**fit, **now}      # one scale, unless the first parts would look tiny
            text = [Picture(main_view, half - 16, 150, only=list(so_far), fresh=new, fit=space), T("Adds: " + ", ".join(dict.fromkeys("%s (%d)" % (p["name"], number[p["name"]]) for p in x["parts"] if p["id"] in new)), small)] + text
        else:
            shown = list(so_far) + [p["id"] for p in x["parts"] if p.get("apart") and i == len(todo) - 1]
            text = [Picture(main_view, half - 16, 150, only=shown or None, done=s["done"], flows=live(s["done"]))] + text
        if s["skills"]:
            text.append(T("How to: " + ", ".join(s["skills"]) + (". See the last pages." if x["cards"] else ""), small))
        cards.append(text)
    grid = [cards[i:i + 2] + [""] * (2 - len(cards[i:i + 2])) for i in range(0, len(cards), 2)]
    line = Table(grid, colWidths=[room / 2] * 2, style=[("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), .5, HexColor("#c9ced2")), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 9)])
    story += [CondPageBreak(230), T("Steps", h2), line]
    for c in x["cards"].values():
        cells = [[Card(p["draw"], room / 3 - 12), B("<b>%d.</b> %s" % (n + 1, e(p["say"])), st("cs", 9, 12))] if p["draw"] else B("<b>%d.</b> %s" % (n + 1, e(p["say"])), st("cs", 9, 12)) for n, p in enumerate(c["panels"])]
        rows_ = [cells[i:i + 3] + [""] * (3 - len(cells[i:i + 3])) for i in range(0, len(cells), 3)]
        story.append(KeepTogether([T("How to " + c["name"], h2)] + ([B("<b>Watch out:</b> " + e(c["warn"]))] if c["warn"] else []) + ([T("You need: " + c["need"], small)] if c["need"] else []) + [Spacer(1, 5), Table(rows_, colWidths=[room / 3] * 3, style=[("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)])]))

    if took:
        rows, unread = ledger.read(took)
        t = ledger.totals(rows)
        if unread or t["bad"]:
            print("  FIX: the ledger has lines that can't be read: " + "; ".join(unread + t["bad"]) + "\nNo page made.")
            return 1
        say, clock, S = ledger.say, ledger.clock, t["sum"]
        L = [[e(n), say(sum(g)), *map(say, g)] for n, g in t["by"]] + [[e(n), "not shown", "", "", "", ""] for n in t["blank"]]
        if t["by"]:
            L.append(["<b>%s</b>" % ("At least" if t["blank"] else "Total"), "<b>%s</b>" % say(sum(S)), *("<b>%s</b>" % say(v) for v in S)])
        W = [[e(n), clock(v), "timed" if how == "timed" else "from memory"] for n, v, how in t["bench"]]
        if W:
            W.append(["<b>Total</b>", "<b>%s</b>" % clock(t["timed"] + t["about"]), "%s of it timed" % clock(t["timed"])])
        M_ = [["<b>%s</b>" % e(q) if big else e(q) for q in (n, c, w)] for n, c, w, big in ledger.spent(t)]
        story.append(KeepTogether([T("What it took", h2)] + ([table(["Money", "", ""], M_, [.4, .2, .4])] if M_ else []) + ([T("Already had, so no spend: " + ", ".join(t["had"]) + ".", small)] if t["had"] else []) + ([Spacer(1, 8)] if M_ else []) + ([table(["Tokens", "All", "Input", "Output", "Cache read", "Cache write"], L, [.3, .14, .14, .14, .14, .14]), T("Copied from Claude Code's own count, which rounds. “Not shown” means the app it ran in has no count. Cache read is Claude going back over the same chat: most of the count, and far cheaper than new input. " + ledger.tokens_at(t), small), Spacer(1, 8)] if L else []) + ([table(["Your time", "", ""], W, [.4, .2, .4])] if W else [])))

    pages = []

    def foot(c, doc):
        pages.append(doc.page)
        c.setFont(reg, 8)
        c.setFillColor(HexColor(SOFT))
        c.drawString(M, 24, "%s. Made %s from the project file. It shows the plan, not proof that it works or holds." % (title[:50], date.today().strftime("%d %B %Y").lstrip("0")))
        c.drawRightString(paper[0] - M, 24, str(doc.page))
        c.setFillColor(accent)
        c.rect(0, paper[1] - 8, paper[0], 8, stroke=0, fill=1)

    doc = BaseDocTemplate(a[2], pagesize=paper, title=title, author="", leftMargin=M, rightMargin=M, topMargin=30, bottomMargin=40)
    doc.addPageTemplates(PageTemplate(frames=[Frame(M, 40, room, paper[1] - 40 - 26, 0, 0, 0, 0)], onPage=foot))
    doc.build(story)
    print("Made %s, %d pages." % (a[2], len(pages)))
    for i, w in enumerate(danger):
        print("  WARNING shown on page 1: " + re.sub("<.*?>", "", w))
    if shutil.which("pdftoppm"):
        base = os.path.splitext(a[2])[0]
        subprocess.run(["pdftoppm", "-r", "60", "-png", a[2], base + "-look"])
        shots = sorted(f for f in os.listdir(os.path.dirname(base) or ".") if f.startswith(os.path.basename(base) + "-look") and f.endswith(".png"))
        shots = [os.path.join(os.path.dirname(base), f) for f in shots]
        im = [Image.open(f).convert("RGB") for f in shots]
        sheet = Image.new("RGB", (sum(q.width + 8 for q in im), max(q.height for q in im)), "#777")
        for i, q in enumerate(im):
            sheet.paste(q, (sum(z.width + 8 for z in im[:i]), 0))
        sheet.save(base + "-look.jpg", quality=88)
        for f in shots:
            os.remove(f)
        print("Look at %s-look.jpg once before you hand the PDF over." % base)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
