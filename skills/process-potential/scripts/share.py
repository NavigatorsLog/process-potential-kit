"""A share card: one picture a maker can post when a project is finished, with their own photo and what the project's files know.

  python3 share.py card.txt card.png

card.txt, one fact a line. Only title and photo are needed. Every other file is optional, and what it doesn't know is left off the card:

  title: A tea timer from one kitchen drawer
  photo: finished.jpg
  look at: 50, 40                       what to keep in view, as a percentage across and down the photo
  went wrong: The first counterweight was too light, so the bag never lifted.
  learned: Balance it with water before you use sand.
  credit: Built from an idea by ...      if it started from someone else's project, as the maker wants it said
  pieces: 10                            counted by the maker, screws included, each kind of glue or tape as one
  badge: Scavenger                      up to two, only if they've earned or entered it
  ledger: ledger.md
  project: project.md
  inventory: inventory.md
  ideas: ideas.json
  idea: The seesaw
  steps: steps.txt
  hide: money, hours                    any of: level, parts, had, money, hours, tries, tokens

"went wrong" and "learned" are the maker's own words. Ask for them, never write them for them. Before you hand it over, look at the card with
them: no faces they haven't cleared, no children, no address, plate or screen in the photo, and nothing on it they'd rather keep to themselves.
It's a new picture, so the place and time a phone hides in a photo don't come along. You never post it. That's theirs to do. Needs Pillow.
"""
import base64, glob, io, json, os, re, sys
from PIL import Image, ImageDraw, ImageFont, ImageOps
import howto, ledger, level, mockup as mk

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, M = 1080, 1350, 56
KEYS = "title|credit|pieces|photo|look at|went wrong|learned|badge|ledger|project|inventory|ideas|idea|steps|hide"
PARTS = ("level", "parts", "had", "money", "hours", "tries", "tokens")


def css(look):
    """The page's own colours for this look, so the card matches the mockup."""
    rows = [q for q in open(os.path.join(HERE, "mockup.html"), encoding="utf-8").read().splitlines() if q.startswith(":root")]
    got = dict(re.findall(r"--(\w+):([^;}]+)", rows[0]))
    got.update(next((dict(re.findall(r"--(\w+):([^;}]+)", q)) for q in rows if "look=%s]" % look in q), {}))
    return got


def lettering(col):
    """font(which, size, weight), from the lettering the pages carry."""
    data = {}
    for q in (q for f in sorted(glob.glob(os.path.join(HERE, "fonts-*.css"))) for q in open(f, encoding="utf-8")):
        m = re.search(r"family: '(.*?)'.*?base64,([\w+/=]+)", q)
        if m:
            data.setdefault(m[1], base64.b64decode(m[2]))

    def font(which, px, weight):
        name = col["disp" if which == "title" else "body"].split(",")[0].strip('"')
        try:
            f = ImageFont.truetype(io.BytesIO(data[name]), px)
            f.set_variation_by_axes([weight] + ([100] if name == "Archivo" else []))
            return f
        except (OSError, KeyError, NotImplementedError, ValueError):
            return ImageFont.load_default(px)
    return font


def wrap(text, f, room):
    lines = [""]
    for w in text.split():
        t = (lines[-1] + " " + w).strip()
        if f.getlength(t) <= room or not lines[-1]:
            lines[-1] = t
        else:
            lines.append(w)
    return lines


def facts(d, bad):
    """What the files know: the level, and up to six numbers, each with a line of words under it."""
    own, rate, look = [], None, "bench"
    base = lambda k: os.path.join(d["dir"], d[k])
    if d.get("ideas") and d.get("inventory"):
        things, *_ = mk.inventory(open(base("inventory"), encoding="utf-8").read())
        src = json.load(open(base("ideas"), encoding="utf-8"))
        raw = next((q for q in src["ideas"] if q["name"].lower() == d.get("idea", src["ideas"][0]["name"]).lower()), None)
        if not raw:
            bad.append("no idea is called " + d["idea"])
            return own, rate, look
        look = src.get("look", "bench")
        x = mk.idea(raw, things, {k.lower(): v for k, v in src.get("looks", {}).items()})
        if d.get("steps"):
            x["steps"], *_ = howto.plan(howto.steps(open(base("steps"), encoding="utf-8").read()), x)
            rate = level.rate(x)
        else:
            print("  LEFT OFF: the level, because it isn't settled without the steps")
        n, m = len({p["name"] for p in x["parts"] if not p.get("apart")}), len(x["moves"])
        own.append(("parts", str(n), "kind%s of part%s" % ("s" * (n != 1), ", %d move%s" % (m, "s" * (m != 1)) if m else "")))
    if d.get("pieces"):
        kinds = own.pop() if own else None
        own.append(("parts", d["pieces"], "piece%s%s" % ("s" * (d["pieces"] != "1"), ", " + kinds[1] + " " + kinds[2].replace("kinds of part", "kinds").replace("kind of part", "kind") if kinds else "")))
    if d.get("ledger"):
        rows, unread = ledger.read(base("ledger"))
        t = ledger.totals(rows)
        if unread or t["bad"]:
            bad.append("the ledger has lines that can't be read: " + "; ".join(unread + t["bad"]))
        had, bought = len(t["had"]), len({n for n, c, _ in t["paid"] if c > 0}) - len({n for n, c, _ in t["paid"] if c < 0})
        if had:
            own.append(("had", "%d of %d" % (had, had + bought), "things already on hand"))
        if t["paid"] or had:
            own.append(("money", ledger.cash(sum(c for _, c, _ in t["paid"]), t["sign"] or "$"), "spent" + (", part from memory" if any(h == "about" for *_, h in t["paid"]) else "")))
        if t["bench"]:
            own.append(("hours", ledger.clock(t["timed"] + t["about"]), "of my time" + (", part from memory" if t["about"] and t["timed"] else ", from memory" if t["about"] else ", timed")))
        if t["by"]:
            own.append(("tokens", ledger.say(sum(t["sum"])), "Claude tokens" + (", at least" if t["blank"] else "")))
    if d.get("project"):
        tried = re.findall(r"^\s*tried [^:\n]+:\s*(.+)$", open(base("project"), encoding="utf-8").read(), re.M | re.I)
        ok = sum(bool(re.search(r"\b(passed|pass|worked)\b", q.split(";")[0], re.I)) and not re.search(r"\b(didn't|not|never|no)\b", q.split(";")[0], re.I) for q in tried)
        if tried:
            own.append(("tries", "%d of %d" % (ok, len(tried)), "things tried that worked"))
    return [q for q in own if q[0] not in d["hide"]], None if "level" in d["hide"] else rate, look


def read(file):
    d, bad = {"badge": [], "hide": [], "dir": os.path.dirname(os.path.abspath(file))}, []
    for raw in open(file, encoding="utf-8").read().splitlines():
        m = re.match(r"\s*(%s)\s*:\s*(.*\S)" % KEYS, raw, re.I)
        if not m:
            if raw.strip():
                bad.append("can't read this line: " + raw.strip()[:60])
            continue
        k = m[1].lower()
        if k == "badge":
            d["badge"] += [m[2]]
        elif k == "hide":
            d["hide"] += [q.strip().lower() for q in m[2].split(",")]
        else:
            d[k] = m[2]
    bad += ["there is no %s: line" % k for k in ("title", "photo") if not d.get(k)]
    bad += ["can't hide “%s”. There are: %s" % (q, ", ".join(PARTS)) for q in d["hide"] if q not in PARTS]
    bad += ["“%s” is %d letters long. Ask for a shorter one, 150 at most" % (k, len(d[k])) for k in ("went wrong", "learned") if len(d.get(k, "")) > 150]
    bad += ["there is no file called " + d[k] for k in ("photo", "ledger", "project", "inventory", "ideas", "steps") if d.get(k) and not os.path.exists(os.path.join(d["dir"], d[k]))]
    if not re.fullmatch(r"\d{1,4}", d.get("pieces", "1")):
        bad.append("write pieces as a whole number, counted by the maker")
    if len(d.get("credit", "")) > 80:
        bad.append("“credit” is %d letters long. 80 at most" % len(d["credit"]))
    if len(d["badge"]) > 2:
        bad.append("two badges at most")
    return d, bad


def main(a):
    if len(a) < 2:
        print(__doc__)
        return 0
    d, bad = read(a[0])
    stats, rate, look = facts(d, bad) if not bad else ([], None, "bench")
    if bad:
        print("\n".join("  FIX: " + b for b in bad) + "\nNo card made.")
        return 1
    col = css(look)
    font = lettering(col)
    room = W - 2 * M

    # the words first, from the bottom up, and the photo gets what's left
    size = 66
    while len(wrap(d["title"], font("title", size, 640), room)) > 2 and size > 44:
        size -= 4
    ft = font("title", size, 640)
    title = wrap(d["title"], ft, room)
    big, small, body, lead = font("title", 46, 640), font("body", 23, 450), font("body", 29, 430), font("body", 29, 700)
    notes = []
    for k, w in (("went wrong", "What went wrong"), ("learned", "What I learned")):
        if d.get(k):
            notes.append((w, wrap(d[k], body, room)))
    rows = [stats[i:i + 3] for i in range(0, len(stats), 3)]
    if len(stats) == 4:
        rows = [stats[:2], stats[2:]]
    under = lambda q: wrap(q[2], small, room / 3 - 20)
    row_h = [66 + 28 * max(len(under(q)) for q in r) for r in rows]
    h_title, h_notes = len(title) * round(size * 1.06) + 26 + (40 if d.get("credit") else 0), sum(38 + 37 * len(q) + 16 for _, q in notes)
    hill = 146 if rate else 0
    foot = 58
    top = H - foot - h_notes - sum(row_h) - (14 if rows else 0) - h_title - hill - (14 if rate else 22)
    if top < 420:
        print("  FIX: too many words to leave room for the photo. Shorten the title, or what went wrong and what was learned.\nNo card made.")
        return 1

    im = Image.new("RGB", (W, H), col["bg"])
    ph = Image.open(os.path.join(d["dir"], d["photo"]))
    icc = ph.info.get("icc_profile")
    ph = ImageOps.exif_transpose(ph)
    if icc:
        try:
            from PIL import ImageCms
            ph = ImageCms.profileToProfile(ph.convert("RGB") if ph.mode not in ("RGB", "CMYK") else ph, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile("sRGB"), outputMode="RGB")
        except Exception:
            pass
    ph = ph.convert("RGB")
    if ph.width < W:
        print("  LOOK: the photo is only %d pixels wide, so it will be soft. Ask for the original if there is one." % ph.width)
    try:
        at = [min(100, max(0, float(q))) / 100 for q in d.get("look at", "50, 50").split(",")]
        at = (at[0], at[1])
    except (ValueError, IndexError):
        print("  FIX: write “look at” as two numbers, such as 50, 40\nNo card made.")
        return 1
    k = max(W / ph.width, top / ph.height)
    w, h = W / k, top / k                                      # the part of the photo that fits, with the point they chose near its middle
    x, y = min(max(at[0] * ph.width - w / 2, 0), ph.width - w), min(max(at[1] * ph.height - h / 2, 0), ph.height - h)
    kept = w * h / (ph.width * ph.height)
    if kept < .7:
        print("  LOOK: the card shows %d%% of the photo. Set “look at” if something is cut off." % round(kept * 100))
    im.paste(ph.resize((W, top), Image.LANCZOS, box=(x, y, x + w, y + h)), (0, 0))
    g = ImageDraw.Draw(im)
    at_y = top
    if rate:                                                   # five hills, each higher than the last. The filled ones have been climbed
        s, n, step = 4, rate["level"], 112
        r = Image.new("RGB", (W * s, hill * s), col["bg"])
        q, low = ImageDraw.Draw(r), (hill - 14) * s
        for i in reversed(range(5)):
            cx, hi = W - M - step * (4.38 - i) - step * .24, 34 + 20 * i
            pts = [((cx - step * .62) * s, low), ((cx - 7) * s, low - hi * s), ((cx + 5) * s, low - (hi - 6) * s), ((cx + step * .62) * s, low)]
            q.polygon(pts, fill=col["y"] if i < n else col["bg"])
            q.line(pts, fill=col["bg"] if i < n else col["soft"], width=3 * s, joint="curve")
        q.rectangle((M * s, low, (W - M) * s, low + 2 * s), fill=col["rule"])
        im.paste(r.resize((W, hill), Image.LANCZOS), (0, top))
        g.text((M, top + 34), rate["name"], font=font("title", 50, 640), fill=col["ink"])
        g.text((M, top + 92), "level %d of 5" % n, font=small, fill=col["soft"])
        at_y += hill
    at_y += 22 if not rate else 14
    for q in title:
        g.text((M, at_y), q, font=ft, fill=col["ink"])
        at_y += round(size * 1.06)
    if d.get("credit"):
        g.text((M, at_y + 10), d["credit"], font=font("body", 26, 450), fill=col["soft"])
        at_y += 40
    at_y += 26
    for r, hh in zip(rows, row_h):
        for i, q in enumerate(r):
            left = M + i * room / (3 if len(stats) != 4 else 2)
            g.text((left, at_y), q[1], font=big, fill=col["y"])
            for j, line in enumerate(under(q)):
                g.text((left, at_y + 56 + 28 * j), line, font=small, fill=col["ink"])
        at_y += hh
    at_y += 14 if rows else 0
    for w, q in notes:
        g.text((M, at_y), w, font=lead, fill=col["ink"])
        for j, line in enumerate(q):
            g.text((M, at_y + 38 + 37 * j), line, font=body, fill=col["ink"])
        at_y += 38 + 37 * len(q) + 16
    tag, f = font("body", 21, 450), font("body", 24, 700)
    g.text((M, H - 44), "Made with Process Potential. The maker's own record, not proof that it's safe to copy.", font=tag, fill=col["soft"])
    left = 28
    for q in d["badge"]:
        wide = f.getlength(q) + 36
        g.rectangle((left, 28, left + wide, 76), fill=col["y"])
        g.text((left + 18, 37), q, font=f, fill=col["yi"])
        left += wide + 12
    im.save(a[1])
    print("Made %s. On it: %s." % (a[1], ", ".join((["level"] if rate else []) + [q[0] for q in stats] + [k for k in ("went wrong", "learned") if d.get(k)]) or "the title and photo"))
    print("Look at it with the maker first: faces, children, an address, a number plate, a screen, or a number they'd rather leave off (hide:).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
