"""Marks the answer on the maker's own photo.

  python3 mark.py photo.jpg marks.json marked.jpg

marks.json, every point as [across, down] in pixels of the photo as you see it:
  {"show": [900, 1100, 1400, 1200],              optional: only this part of the photo, as left, top, width, height
   "marks": [{"at": [1240, 1610], "say": "Turn this screw a quarter left", "size": 60},
             {"from": [1000, 1500], "to": [1300, 1500], "say": "Cut along here", "kind": "cut"},
             {"at": [1700, 1900], "say": "Sharp edge", "kind": "danger"}]}

kind: spot (a ring, the usual one), arrow or cut (these take "from" and "to"), danger. size is the ring's radius in pixels.
The numbers sit beside the spot, never on it, and the words go under the photo. Six marks at most. Needs Pillow.
"""
import json, math, sys
from PIL import Image, ImageDraw, ImageFont, ImageOps

COLOR = {"spot": (255, 214, 10), "arrow": (64, 200, 255), "cut": (255, 255, 255), "danger": (255, 59, 48)}
WIDE = 1400


def font(px):
    try:
        return ImageFont.load_default(px)
    except TypeError:
        return ImageFont.load_default()


def wrap(d, text, f, room):
    lines = [""]
    for w in text.split():
        t = (lines[-1] + " " + w).strip()
        if d.textlength(t, font=f) > room and lines[-1]:
            lines.append(w)
        else:
            lines[-1] = t
    return lines


def main(a):
    if len(a) < 3:
        print(__doc__)
        return 0
    im = ImageOps.exif_transpose(Image.open(a[0]))
    if im.info.get("icc_profile"):
        icc = im.info["icc_profile"]
    else:
        icc = None
    im = im.convert("RGB")
    m = json.load(open(a[1], encoding="utf-8"))
    x0, y0, w, h = m.get("show") or (0, 0, *im.size)
    im = im.crop((x0, y0, x0 + w, y0 + h))
    k = WIDE / w
    im = im.resize((WIDE, round(h * k)), Image.LANCZOS)
    W, H = im.size
    d, r, bad, taken, rows = ImageDraw.Draw(im), 30, [], [], []
    P = lambda p: ((p[0] - x0) * k, (p[1] - y0) * k)
    marks = m["marks"]
    if len(marks) > 6:
        bad.append("%d marks are too many for one picture. Make two." % len(marks))

    def line(p, q, c, wide=7):
        d.line([p, q], fill=(0, 0, 0), width=wide + 6)
        d.line([p, q], fill=c, width=wide)

    spots = [P(q[s]) for q in marks for s in ("at", "from", "to") if s in q]
    for i, q in enumerate(marks, 1):
        kind = q.get("kind", "arrow" if "from" in q else "spot")
        c = COLOR[kind]
        for s in ("at", "from", "to"):
            if s in q and not (0 <= P(q[s])[0] <= W and 0 <= P(q[s])[1] <= H):
                bad.append("mark %d is outside the picture" % i)
        if "from" in q:
            p, e = P(q["from"]), P(q["to"])
            if kind == "cut":
                n = max(3, int(math.dist(p, e) / 36))
                for j in range(n):
                    f = lambda u: (p[0] + (e[0] - p[0]) * u, p[1] + (e[1] - p[1]) * u)
                    line(f(j / n), f((j + .6) / n), c, 5)
            else:
                line(p, e, c)
                g = math.atan2(e[1] - p[1], e[0] - p[0])
                for s in (2.6, -2.6):
                    line(e, (e[0] + 34 * math.cos(g + s), e[1] + 34 * math.sin(g + s)), c)
            c0, R = p, 12
        else:
            c0, R = P(q["at"]), max(18, q.get("size", 40) * k)
            for grow, col, wide in ((3, (0, 0, 0), 13), (0, c, 7)):
                d.ellipse([c0[0] - R - grow, c0[1] - R - grow, c0[0] + R + grow, c0[1] + R + grow], outline=col, width=wide)
        # the number goes where it covers no mark and no other number
        best = max(((c0[0] + (R + r + 16) * math.cos(t), c0[1] + (R + r + 16) * math.sin(t)) for t in [j * math.pi / 8 for j in range(16)]),
                   key=lambda b: min([math.dist(b, s) for s in taken + spots] + [150]) + min(0, b[0] - r, b[1] - r, W - r - b[0], H - r - b[1]) * 20)
        taken.append(best)
        d.ellipse([best[0] - r, best[1] - r, best[0] + r, best[1] + r], fill=c, outline=(0, 0, 0), width=4)
        d.text(best, str(i), font=font(40), fill=(255, 255, 255) if kind == "danger" else (0, 0, 0), anchor="mm")
        rows.append((i, c, kind, wrap(d, ("Danger: " if kind == "danger" else "") + q["say"], font(38), W - 130)))
    foot = sum(len(t) * 48 + 22 for *_, t in rows) + 24
    out = Image.new("RGB", (W, H + foot), (24, 24, 24))
    out.paste(im, (0, 0))
    d, y = ImageDraw.Draw(out), H + 22
    for i, c, kind, t in rows:
        d.ellipse([28, y - 4, 28 + 52, y + 48], fill=c)
        d.text((54, y + 22), str(i), font=font(34), fill=(255, 255, 255) if kind == "danger" else (0, 0, 0), anchor="mm")
        for s in t:
            d.text((104, y), s, font=font(38), fill=(255, 255, 255))
            y += 48
        y += 22
    out.save(a[2], quality=88, **({"icc_profile": icc} if icc else {}))
    for b in bad:
        print("  FIX: " + b)
    print("Made %s. Look at it before you send it: is every mark on the thing it names?" % a[2])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
