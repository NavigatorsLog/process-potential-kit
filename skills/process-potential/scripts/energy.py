"""What drives the thing: the energy in an idea, and the path it takes. mockup.py and final.py use this; mockup.md describes "flows".

It checks that each path makes sense on paper. It doesn't work out how strong a flow is, and it can't say anything is safe.
"""
import re

#        what the maker reads, colour, sign
KINDS = {"electric": ("Electricity", "#ffc400", "+"), "water": ("Water", "#2f9bff", "~"), "air": ("Air", "#8fd3e8", "~"), "steam": ("Steam", "#c9b6ff", "~"),
         "heat": ("Heat", "#ff5a36", "~"), "fire": ("Fire", "#ff3b1f", "^"), "gravity": ("Weight", "#c58bff", "v"), "magnet": ("Magnetism", "#ff5fa8", "U"),
         "spring": ("Spring", "#58d68d", "z"), "push": ("Push", "#58d68d", ">"), "grains": ("Falling grains", "#e8b45a", ":"), "light": ("Light", "#ffe680", "*"), "sound": ("Sound", "#9fb4c8", ")")}
HURTS = {"electric", "steam", "heat", "fire"}
HINTS = (("electric", r"batter|\bled\b|motor|solenoid|buzzer|circuit|charger|usb"), ("magnet", r"magnet"), ("fire", r"candle|burner|torch|flame"), ("air", r"\bfan\b|blower|balloon"), ("water", r"pump|hose|tap\b"))


def check(d, parts, moves):
    """Reads an idea's flows. Returns them with what is wrong, what is still open, and warnings to show."""
    ids, names = {p["id"]: p for p in parts}, [m.get("name") for m in moves]
    flows, wrong, ask, warn = [], [], [], []
    for i, f in enumerate(d.get("flows") or []):
        n = f.get("name") or "flow %d" % (i + 1)
        kind = f.get("kind")
        if kind not in KINDS:
            wrong.append('%s: "kind" is one of %s' % (n, ", ".join(KINDS)))
            continue
        path, lost = [], []
        for q in f.get("path") or []:
            at = q.get("at") if isinstance(q, dict) else q if isinstance(q, list) else None
            on = q.get("on") if isinstance(q, dict) else q if isinstance(q, str) else None
            if on is not None and on not in ids:
                lost.append(str(on))
            elif at is not None and not (len(at) == 3 and all(isinstance(v, (int, float)) for v in at)) or at is None and on is None:
                lost.append(str(q))
            else:
                path.append({"on": on, "at": at or ids[on]["mid"]})
        if lost:
            wrong.append("%s: its path names something that isn't there: %s" % (n, ", ".join(lost)))
        if len(path) < 2:
            wrong.append('%s: "path" needs at least two points, in the order it flows' % n)
            continue
        for k in ("during", "after", "until"):
            if f.get(k) and f[k] not in names:
                wrong.append('%s: "%s" names a move, and no move is called %s' % (n, k, f[k]))
        if not f.get("from"):
            ask.append('%s: no "from". What drives it?' % n)
        if not f.get("say"):
            ask.append('%s: no "say". What does it do, in one sentence?' % n)
        if (f.get("during") or f.get("after") or f.get("until")) and not f.get("off"):
            ask.append('%s: no "off". What holds it back while it isn\'t flowing?' % n)
        if kind == "electric":
            if path[0] != path[-1]:
                wrong.append("%s: electricity needs a way back. End the path where it starts, at the battery" % n)
            v = re.search(r"([\d.]+)\s*(?:v\b|volt)", str(f.get("from", "")), re.I)
            if not v:
                ask.append('%s: say how many volts in "from"' % n)
            if (v and float(v[1]) > 24 or re.search(r"\b(wall|mains|outlet|socket)\b", str(f.get("from", "")), re.I)) and not f.get("danger"):
                wrong.append("%s: that can badly hurt someone. Say so in \"danger\", and give no building steps for that part" % n)
            elif not f.get("after") and not f.get("until") and not f.get("always"):
                ask.append('%s: it flows from the moment the battery goes in. If there is a switch, name its move in "after". If not, write "always": true' % n)
        if kind in HURTS - {"electric"} and not f.get("danger"):
            wrong.append('%s: "danger" has to say what it could do to someone, and what keeps it away from them' % n)
        if f.get("danger"):
            warn.append("%s: %s" % (n, f["danger"]))
        flows.append({**{k: f.get(k) or "" for k in ("from", "say", "off", "during", "after", "until", "danger")}, "name": n, "kind": kind, "path": path, "color": KINDS[kind][1], "label": KINDS[kind][0]})
    if not d.get("flows"):
        if moves:
            ask.append('no "flows": what makes it move, and by what path? Weight, a hand, a spring, a battery. The page can\'t show the energy without it')
    shown = {f["kind"] for f in flows}
    for kind, words in HINTS:
        by = next((p["id"] for p in parts if re.search(words, "%s %s %s" % (p["id"], p.get("use") or "", p.get("get") or ""), re.I)), None)
        if by and kind not in shown and (d.get("flows") or not moves):
            ask.append('%s is in this, and no flow shows its %s' % (by, KINDS[kind][0].lower()))
    return flows, wrong, ask, warn


def flowing(f, moves, done):
    """Whether it flows now. `done` says how far each move has gone, by its place in the list."""
    far = lambda n: next((done.get(i, 0) for i, m in enumerate(moves) if m.get("name") == n), 0)
    if f["after"] and far(f["after"]) < .98 or f["until"] and far(f["until"]) > .02:
        return False
    return not f["during"] or far(f["during"]) > .02


def words(f):
    """One flow as a line of text, for the project file."""
    way = " > ".join(dict.fromkeys(q["on"] for q in f["path"] if q["on"]))
    when = [w + " “%s”" % f[k] for k, w in (("after", "after"), ("during", "while"), ("until", "until")) if f[k]]
    return ". ".join(filter(None, [f["say"].rstrip("."), "From " + f["from"].rstrip(".") if f["from"] else "", "Path: " + way if way else "", "Flows " + ", ".join(when) if when else "", "Held back by: " + f["off"].rstrip(".") if f["off"] else ""]))
