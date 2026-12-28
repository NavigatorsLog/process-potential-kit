"""Reads steps.txt, and holds picture cards for the hand skills that steps quietly assume.

  python3 howto.py                                 lists the cards
  python3 howto.py "strip wire" card.html          one card as a page, for when a chat needs it now. Name several with commas between

steps.txt, for mockup.py and final.py:

  idea: The seesaw                                 which idea in ideas.json. Leave it out if there is one
  title: / say: / need: / paper: letter or A4      need: what the parts list doesn't show
  step base, post: Screw the post on. Check: it doesn't rock.
  step Pull the stopper: Do it ten times.          a move's name shows the picture after that move, with the energy flowing
  step: Let the glue dry overnight.                no name: the picture stays as it was
  skill sand the edge: Fold the paper round a block. | Rub along the grain. | Stop when nothing catches your sleeve.

Words in a step such as "strip" or "solder" bring in the card by themselves. A skill with no card is listed as OPEN.
A `skill` line adds one in words. The pictures are drawn by hand in the code below, not photographs.
"""
import html, json, math, re, sys

INK, WIRE, WIRE2, COPPER, STEEL, WOOD, PINK, GOOD, BAD, PAPER = "#1d2a27", "#d6402f", "#2c6bb3", "#d98b4a", "#a9b4b8", "#dcb27c", "#efb99a", "#17724f", "#b3200e", "#faf6ec"
W, H = 240, 150


class Pic(list):
    """Lines, shapes and words, so a page and a PDF can draw the same picture."""

    def poly(self, pts, fill=None, line=INK, w=1.6, shut=True):
        self.append(["p", [[round(x, 1), round(y, 1)] for x, y in pts], fill, line, w, shut])
        return self

    def line(self, *pts, color=INK, w=1.6):
        return self.poly(pts, None, color, w, False)

    def box(self, x, y, w, h, fill=None, line=INK, lw=1.6):
        return self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], fill, line, lw)

    def dot(self, x, y, r, fill=None, line=INK, w=1.6):
        self.append(["c", x, y, r, fill, line, w])
        return self

    def say(self, x, y, s, size=12, color=INK, at="middle"):
        self.append(["t", x, y, s, size, color, at])
        return self

    def arrow(self, a, b, color=GOOD, w=3):
        d = math.atan2(b[1] - a[1], b[0] - a[0])
        self.line(a, (b[0] - 7 * math.cos(d), b[1] - 7 * math.sin(d)), color=color, w=w)
        return self.poly([b, (b[0] - 12 * math.cos(d - .5), b[1] - 12 * math.sin(d - .5)), (b[0] - 12 * math.cos(d + .5), b[1] - 12 * math.sin(d + .5))], color, None, 0)

    def curve(self, f, n=24, **k):
        return self.line(*[f(i / n) for i in range(n + 1)], **k)

    def wire(self, a, b, color=WIRE, w=12):
        return self.line(a, b, color=INK, w=w + 3).line(a, b, color=color, w=w)

    def bare(self, x, y, n, spread=0, side=1, cut=0):
        for i in range(5):
            o = (i - 2)
            self.line((x, y + o * 1.7), (x + side * (n * (.45 if i < cut else 1)), y + o * (1.7 + spread)), color=COPPER, w=2)
        return self

    def twist(self, x, y, n, w=5):
        self.line((x, y), (x + n, y), color=COPPER, w=w)
        for i in range(int(n // 7)):
            self.line((x + 2 + i * 7, y + w / 2), (x + 6 + i * 7, y - w / 2), color="#8f5423", w=1.2)
        return self

    def no(self, x, y, r):
        return self.dot(x, y, r, None, BAD, 4).line((x - r * .7, y - r * .7), (x + r * .7, y + r * .7), color=BAD, w=4)

    def tick(self, x, y):
        return self.line((x - 7, y), (x - 2, y + 6), (x + 8, y - 7), color=GOOD, w=4)

    def cross(self, x, y):
        return self.line((x - 6, y - 6), (x + 6, y + 6), color=BAD, w=4).line((x - 6, y + 6), (x + 6, y - 6), color=BAD, w=4)

    def iron(self, x, y, flip=1):
        return self.poly([(x, y), (x + flip * 9, y - 20), (x + flip * 17, y - 15)], STEEL).poly([(x + flip * 9, y - 20), (x + flip * 34, y - 62), (x + flip * 48, y - 54), (x + flip * 17, y - 15)], "#34464e")

    def cell(self, x, y, w=54, h=20):
        return self.box(x, y, w, h, "#3b4a54").box(x + w, y + 6, 4, h - 12, STEEL).box(x + w - 14, y, 14, h, COPPER).say(x + 16, y + 15, "–", 14, "#fff").say(x + w - 7, y + 15, "+", 13, "#fff")

    def probe(self, x, y, color, lean):
        return self.line((x, y), (x + lean * .3, y - 16), color=STEEL, w=3).line((x + lean * .3, y - 16), (x + lean, y - 56), color=color, w=9)


def strip():
    a = Pic().wire((20, 80), (212, 80)).line((158, 58), (158, 102), color=INK, w=1.2)
    a.line((158, 118), (212, 118), w=1.2).line((158, 113), (158, 123), w=1.2).line((212, 113), (212, 123), w=1.2).say(185, 138, "12 mm")
    b = Pic().wire((14, 82), (150, 82)).poly([(128, 30), (166, 30), (166, 74), (150, 74), (147, 79), (144, 74), (128, 74)], STEEL).poly([(128, 134), (166, 134), (166, 90), (150, 90), (147, 85), (144, 90), (128, 90)], STEEL)
    b.wire((166, 82), (196, 82)).arrow((178, 112), (228, 112)).say(202, 134, "pull").say(64, 60, "hold here")
    c = Pic().box(10, 104, 220, 16, WOOD).wire((24, 95), (206, 95)).poly([(150, 88), (157, 30), (178, 30), (176, 62)], STEEL).box(154, 6, 26, 26, "#34464e")
    c.curve(lambda t: (92 + 24 * math.cos(math.pi * (1 + t)), 78 + 16 * math.sin(math.pi * (1 + t))), color=GOOD, w=3).poly([(116, 82), (109, 71), (122, 70)], GOOD, None, 0).say(90, 50, "roll the wire").say(120, 140, "only as deep as the plastic")
    d = Pic().wire((14, 46), (120, 46)).bare(121, 46, 52).tick(212, 46).wire((14, 108), (120, 108)).bare(121, 108, 52, cut=2).cross(212, 108).say(66, 76, "all strands whole").say(66, 138, "strands cut: start again")
    e = Pic().wire((14, 46), (106, 46)).bare(107, 46, 46, 2.6).arrow((120, 68), (120, 92)).wire((14, 112), (106, 112)).twist(107, 112, 46).say(196, 50, "loose").say(196, 116, "twisted")
    return [(a, "Mark about 12 mm from the end. That's the part to bare."), (b, "With wire strippers: use the notch that just closes round the copper. Squeeze, then pull straight off."),
            (c, "No strippers? Lay it on a board and roll it under a craft knife. Press lightly, and keep your other hand well clear of the blade."), (d, "Slide the plastic off and look closely. If strands came off with it, snip the end and start again."), (e, "Twist the strands together so no hair sticks out. One loose hair can touch the wrong thing.")]


def scrap():
    a = Pic().wire((20, 62), (76, 62), "#4b5358", 8).box(76, 44, 30, 36, "#4b5358").box(106, 50, 18, 5, STEEL).box(106, 69, 18, 5, STEEL).no(74, 62, 38).cell(150, 40).arrow((178, 72), (178, 104)).say(178, 126, "batteries out").say(70, 126, "no wall plugs")
    b = Pic().box(12, 96, 84, 14, "#2f7a4d").dot(70, 96, 5, STEEL).curve(lambda t: (70 + 150 * t, 92 - 44 * math.sin(t * 2.2)), color=INK, w=11).curve(lambda t: (70 + 150 * t, 92 - 44 * math.sin(t * 2.2)), color=WIRE2, w=8)
    b.line((88, 40), (100, 82), color=BAD, w=3).say(96, 32, "cut here").say(54, 130, "old board").say(180, 90, "keep this length")
    c = Pic().wire((14, 44), (110, 44)).bare(111, 44, 40, 1.2).wire((14, 108), (110, 108), WIRE2).line((111, 108), (156, 108), color=COPPER, w=6).say(14, 74, "many strands: bends", at="start").say(14, 138, "one solid wire: stays put", at="start")
    d = Pic().curve(lambda t: (18 + 130 * t, 58 + 12 * math.sin(t * 9)), color="#8a4a22", w=4).box(118, 40, 44, 14, "#c9b48a").box(118, 66, 44, 14, "#c9b48a").arrow((112, 96), (166, 96)).say(138, 118, "sand").line((176, 60), (226, 60), color="#f0a562", w=5).say(200, 84, "bright")
    return [(a, "Take wire only from things that never plug into a wall, with the batteries out. Leave power supplies, microwaves, old TVs and camera flashes shut: they can hold a charge after they're unplugged."), (b, "Snip it close to the old board, so you keep all the length."),
            (c, "Many thin strands suit anything that moves. One solid wire holds a shape, but snaps if it's bent often."), (d, "Thin brown or coppery wire from a motor looks bare but has a clear coat. Sand the end until it's bright, or nothing will connect.")]


def join():
    a = Pic().wire((10, 74), (78, 74)).twist(80, 74, 34).wire((230, 74), (162, 74), WIRE2).twist(126, 74, 34).say(97, 104, "20 mm").say(143, 56, "20 mm")
    b = Pic().wire((10, 74), (84, 74)).wire((230, 74), (156, 74), WIRE2)
    for s in (0, 1):
        b.curve(lambda t: (86 + 68 * t, 74 + 6 * math.sin(t * 25 + s * math.pi)), 60, color=COPPER if s else "#b96f33", w=4)
    b.arrow((96, 104), (144, 104)).say(120, 126, "twist tight")
    c = Pic().wire((10, 74), (84, 74)).wire((230, 74), (156, 74), WIRE2).box(70, 65, 100, 18, "#30363a")
    for i in range(6):
        c.line((78 + i * 16, 83), (86 + i * 16, 65), color="#6d777c", w=1.2)
    c.say(120, 110, "no copper showing").tick(120, 126)
    d = Pic().wire((44, 74), (84, 74)).wire((196, 74), (156, 74), WIRE2).box(76, 65, 88, 18, "#30363a").arrow((40, 74), (10, 74)).arrow((200, 74), (230, 74)).say(120, 112, "a gentle tug")
    return [(a, "Bare about 20 mm on both wires."), (b, "Cross them in the middle and wind each one tightly round the other."), (c, "Wrap electrical tape past the copper on both sides, onto the plastic."), (d, "Tug it. If it slips, undo it and twist it again. For a joint that moves or has to last, solder it before you tape.")]


def meter():
    def face(p, x, y, s, c=INK):
        return p.box(x, y, 62, 92, "#e6b325").box(x + 8, y + 8, 46, 22, "#dfe8dc").say(x + 31, y + 25, s, 14, c).dot(x + 31, y + 54, 14, "#34464e").line((x + 31, y + 54), (x + 40, y + 45), color="#fff", w=2.5).dot(x + 20, y + 81, 4, "#111").dot(x + 42, y + 81, 4, BAD)
    a = face(Pic(), 24, 26, "Ω").say(158, 50, "Ω, at 200", 13).say(158, 68, "or the beep sign", 13).say(158, 100, "black in COM").say(158, 118, "red in VΩ", 12, BAD)
    b = face(Pic(), 24, 30, "0.3").probe(170, 110, "#222", -34).probe(172, 110, BAD, 34).say(171, 134, "near 0, or a beep")
    c = face(Pic(), 10, 24, "0.4").wire((112, 108), (206, 108), WIRE2).bare(207, 108, 14).bare(111, 108, 14, 0, -1).probe(99, 106, "#222", -6).probe(219, 106, BAD, 6).tick(160, 78).say(158, 138, "joined")
    d = face(Pic(), 10, 24, "OL").wire((112, 108), (148, 108), WIRE2).wire((172, 108), (206, 108), WIRE2).bare(207, 108, 14).bare(111, 108, 14, 0, -1).probe(99, 106, "#222", -6).probe(219, 106, BAD, 6).cross(160, 78).say(160, 138, "1 or OL: a gap")
    return [(a, "Take the battery out of the thing you're testing. Turn the meter to the beep sign, or to 200 in the Ω part."), (b, "Touch the two tips together first. It should beep or read near 0. If it doesn't, check the meter before you blame the wire."),
            (c, "Touch one tip to the bare metal at each end. A beep, or a low number, means the path is joined."), (d, "A 1 at the left, or OL, means there's a gap somewhere. Move one tip along until you find it.")]


def solder():
    a = Pic().box(20, 104, 100, 10, WOOD).poly([(36, 104), (52, 52), (60, 52), (76, 104)], None, INK, 3).iron(50, 104, 1).say(168, 46, "window open").say(168, 66, "glasses on").say(168, 86, "iron in its stand").say(168, 128, "tip: 350 °C", 13, BAD)
    b = Pic().wire((10, 98), (84, 98)).wire((230, 98), (156, 98), WIRE2).twist(86, 98, 68, 8).iron(120, 104, 1).say(60, 40, "count to two")
    c = Pic().wire((10, 98), (84, 98)).wire((230, 98), (156, 98), WIRE2).twist(86, 98, 68, 8).iron(128, 104, 1).line((38, 40), (108, 93), color="#cfd6d8", w=4).say(48, 30, "solder").say(120, 134, "touch it to the wire, not the iron")
    d = Pic().wire((10, 90), (84, 90)).wire((230, 90), (156, 90), WIRE2).poly([(80, 90), (96, 82), (120, 80), (144, 82), (160, 90), (144, 98), (120, 100), (96, 98)], "#cfd6d8").say(120, 60, "hold still").say(120, 126, "count to five")
    e = Pic()
    for x, g in ((62, 1), (178, 0)):
        e.box(x - 44, 96, 88, 8, "#2f7a4d").line((x, 40), (x, 112), color=STEEL, w=6)
        e.poly([(x - 26, 96), (x - 9, 88), (x - 4, 66), (x + 4, 66), (x + 9, 88), (x + 26, 96)], "#cfd6d8") if g else e.dot(x, 82, 14, "#cfd6d8")
    e.tick(62, 128).cross(178, 128).say(112, 60, "hugs", 11).say(214, 62, "ball", 11)
    return [(a, "Set up first. The metal end burns skin at once and stays hot for minutes, so it goes back in its stand every time."), (b, "Lay the hot tip against the joint and wait about two seconds. You're heating the wire, not the solder."), (c, "Feed solder onto the wire, on the far side from the tip. It should melt and soak in by itself."),
            (d, "Take the solder away, then the iron. Don't move the joint until it has gone solid."), (e, "Good: smooth, and it hugs the wire like a small hill. Bad: a ball that sits on top. Heat a bad one again.")]


def drill():
    def bit(p, x, y):
        p.box(x - 4, y - 44, 8, 44, STEEL).poly([(x - 4, y), (x + 4, y), (x, y + 7)], STEEL).box(x - 11, y - 66, 22, 22, "#34464e")
        for i in range(5):
            p.line((x - 4, y - 6 - i * 8), (x + 4, y - 11 - i * 8), w=1.2)
        return p
    a = Pic().box(30, 84, 180, 14, WOOD).box(30, 98, 180, 14, "#b98d5b").poly([(38, 62), (62, 62), (62, 84), (54, 84), (54, 70), (46, 70), (46, 126), (62, 126), (62, 112), (70, 112), (70, 134), (38, 134)], STEEL).say(146, 76, "your piece").say(146, 132, "scrap wood")
    b = Pic().box(30, 98, 180, 20, WOOD).poly([(116, 96), (110, 52), (130, 52), (124, 96)], STEEL).box(112, 28, 16, 24, "#34464e").poly([(116, 97), (124, 97), (120, 103)], INK).say(180, 60, "a small dent").say(66, 60, "nail or punch")
    c = bit(Pic().box(30, 98, 180, 20, WOOD), 120, 98).line((158, 98), (158, 40), w=1.2).line((158, 88), (168, 88), (168, 98), w=1.2).say(196, 66, "straight up").say(56, 66, "slow start")
    d = bit(Pic().box(30, 84, 180, 14, WOOD).box(30, 98, 180, 14, "#b98d5b"), 120, 100).say(190, 54, "ease off here").say(120, 134, "into the scrap")
    return [(a, "Clamp your piece on top of scrap wood. Never hold it in your hand. Thin metal grabs the bit and spins, so clamp it flat."), (b, "Press a small dent where the hole goes, so the bit can't wander."), (c, "Keep the drill straight up and start slowly. Press lightly and let the bit do the cutting."), (d, "Ease off just before it comes through. The scrap underneath stops it tearing the back.")]


CARDS = {
    "find wire in scrap": dict(ask="Do you know which wire in the pile is good to use?", need="side cutters", warn="Nothing that plugs into a wall, even when it's unplugged.", words=r"(salvag|scrap|reus|from (the|an?) old)\w*[^.]{0,30}\b(wire|cable)|\b(wire|cable)s?\b[^.]{0,30}(from|out of) (the|your|an?) (scrap|old|pile|toy|drawer)", make=scrap),
    "strip wire": dict(ask="Have you stripped wire before?", need="wire strippers, or a craft knife and a board", warn="Only wire that is cut loose from everything at both ends.", words=r"\bstrip(s|ped|ping)?\b(?! of)[^.]{0,40}\b(wire|cable|insulation|plastic|lead|end)|\bbar(e|ed|ing)\b[^.]{0,25}\b(wire|end|copper|lead|strand)|\bwires?\b[^.]{0,20}\bbare\b", make=strip),
    "join two wires": dict(ask="Have you joined two wires before?", need="electrical tape", warn="For battery projects only, never for anything that plugs into a wall.", words=r"\b(join|splice|connect|twist)\w*\b[^.]{0,40}\b(wires?|leads?|strands?)\b", make=join),
    "check it with a meter": dict(ask="Have you used a multimeter?", need="a multimeter", warn="Never put the tips in a wall socket.", words=r"\b(multi)?meter\b|\bcontinuity\b|\bprobes?\b", make=meter),
    "solder a joint": dict(ask="Have you soldered before?", need="soldering iron with a stand, solder for electronics, glasses", warn="The tip burns at once, and the smoke shouldn't be breathed in. Wash your hands afterwards.", words=r"\bsolder", make=solder),
    "drill a hole": dict(ask="Have you drilled small holes before?", need="a drill, clamps, scrap wood, glasses", warn="Wear glasses, and keep sleeves, hair and gloves away from the bit.", words=r"\bdrill(s|ed|ing)?\b", make=drill),
}
NO_CARD = (("sawing", r"\bsaw(s|n|ed|ing)?\b"), ("cutting with a knife", r"\b(craft|utility|sharp) knife\b|\bcut\b[^.]{0,20}\bknife\b"), ("sewing", r"\bsew|\bstitch"), ("crimping", r"\bcrimp"), ("filing", r"\bfile (it|the|down|off)"), ("riveting", r"\brivet"), ("hot glue", r"\bhot glue"),
           ("mixing epoxy", r"\bepoxy"), ("bending wire to a shape", r"\bbend\b[^.]{0,25}\b(loop|hook|wire)"), ("tapping a thread", r"\btap (a|the) thread"), ("welding", r"\bweld"), ("tying a knot that holds", r"\bknot\b"))


def card(name):
    c = CARDS[name]
    return {"name": name, "ask": c["ask"], "need": c["need"], "warn": c["warn"], "panels": [{"draw": list(p), "say": s} for p, s in c["make"]()]}


def steps(text):
    d = {"idea": "", "title": "", "say": "", "paper": "letter", "need": "", "steps": [], "skills": {}}
    last = None
    for raw in text.splitlines():
        m = re.match(r"\s*(idea|title|say|paper|need)\s*:\s*(.+)", raw, re.I)
        s = re.match(r"\s*step\b\s*([^:]*):\s*(.+)", raw, re.I)
        k = re.match(r"\s*skill\s+([^:]+?)\s*:\s*(.+)", raw, re.I)
        if m:
            d[m[1].lower()], last = m[2].strip(), None
        elif k:
            last = k[1].lower()
            d["skills"][last] = k[2].strip()
        elif s:
            last = None
            d["steps"].append(([q.strip() for q in s[1].split(",") if q.strip()], s[2].strip()))
        elif raw.strip() and last:
            d["skills"][last] += " " + raw.strip()
        elif raw.strip() and d["steps"]:
            d["steps"][-1] = (d["steps"][-1][0], d["steps"][-1][1] + " " + raw.strip())
    return d


def plan(words, x):
    """Each step with the parts it adds, how far the moves have gone, and the skills it takes. Then what is wrong, and what is open."""
    flat = lambda s: re.sub(r"\s+", " ", re.sub(r"[,;:=+*/()]", " ", s)).strip().lower()
    know = {flat(p["id"]): [p["id"]] for p in x["parts"]}
    for p in x["parts"]:
        ids = [q["id"] for q in x["parts"] if q["name"] == p["name"]]
        know[flat(p["name"])] = ids
    moves = {flat(m["name"]): i for i, m in enumerate(x["moves"])}
    out, bad, ask, seen, done, used, bare = [], [], [], [], {}, {}, set()
    for n, (names, text) in enumerate(words["steps"], 1):
        new, now = [], done
        for q in names:
            if flat(q) in know:
                new += [i for i in know[flat(q)] if i not in seen + new]
            elif flat(q) in moves:
                i = moves[flat(q)]
                now = {j: 1 for j in range(i + 1) if not x["moves"][j].get("back") or j == i}
            else:
                bad.append('step %d: no part or move is called "%s"' % (n, q))
        if new:
            now = {}
        done, seen = now, seen + new
        need = [k for k, c in CARDS.items() if re.search(c["words"], text, re.I)] + [k for k in words["skills"] if re.search(r"\b%s\b" % re.escape(k), text, re.I)]
        bare |= {k for k, w in NO_CARD if re.search(w, text, re.I)}
        for k, w in NO_CARD:
            if re.search(w, text, re.I) and not any(k.split()[0][:4] in s for s in words["skills"]):
                ask.append('step %d takes a skill with no card: %s. Ask if they\'ve done it, and draw it if they haven\'t' % (n, k))
        for k in need:
            used.setdefault(k, n)
        out.append({"new": new, "done": now, "text": text, "skills": need})
    for k, n in used.items():
        if k in CARDS:
            ask.append('step %d takes a skill: %s. Its card is in the page. Ask: "%s"' % (n, k, CARDS[k]["ask"]))
        else:
            ask.append('step %d: the skill "%s" is in words only. Draw it if you can' % (n, k))
    bad += ["no step adds the " + p["id"] for p in x["parts"] if p["id"] not in seen and not p.get("apart")]
    if not words["steps"]:
        bad.append("there are no steps")
    x["hands"] = sorted(set(used) | bare)
    x["cards"] = {k: card(k) if k in CARDS else {"name": k, "ask": "", "need": "", "warn": "", "panels": [{"draw": None, "say": s.strip()} for s in words["skills"][k].split("|")]} for k in used}
    return out, bad, ask


def svg(prims):
    """One picture as SVG."""
    o = ['<svg viewBox="0 0 %d %d" role="img" aria-hidden="true" style="background:%s;display:block;width:100%%">' % (W, H, PAPER)]
    for q in prims:
        if q[0] == "p":
            o.append('<poly%s points="%s" fill="%s" stroke="%s" stroke-width="%s" stroke-linejoin="round" stroke-linecap="butt"/>' % ("gon" if q[5] else "line", " ".join("%s,%s" % tuple(p) for p in q[1]), q[2] or "none", q[3] or "none", q[4]))
        elif q[0] == "c":
            o.append('<circle cx="%s" cy="%s" r="%s" fill="%s" stroke="%s" stroke-width="%s"/>' % (q[1], q[2], q[3], q[4] or "none", q[5] or "none", q[6]))
        else:
            o.append('<text x="%s" y="%s" font-size="%s" fill="%s" text-anchor="%s" font-family="sans-serif">%s</text>' % (q[1], q[2], q[4], q[5], q[6], html.escape(q[3])))
    return "".join(o) + "</svg>"


def main(a):
    if not a or a[0] in ("-h", "--help"):
        print(__doc__ if a else "\n".join("%s  (%s)" % (k, c["ask"]) for k, c in CARDS.items()))
        return 0
    names = [q.strip().lower() for q in a[0].split(",")]
    lost = [q for q in names if q not in CARDS]
    if lost or len(a) < 2:
        print("No card is called %s. There are: %s" % (", ".join(lost), ", ".join(CARDS)) if lost else "Name the page to make, such as card.html")
        return 1
    e, out = html.escape, []
    for c in map(card, names):
        out.append("<section><h1>%s</h1><p class=w><b>Watch out:</b> %s</p><p>You need: %s</p><ol>%s</ol></section>" % (e(c["name"].capitalize()), e(c["warn"]), e(c["need"]), "".join("<li>%s<p>%s</p></li>" % (svg(p["draw"]), e(p["say"])) for p in c["panels"])))
    with open(a[1], "w", encoding="utf-8") as f:
        f.write("""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><style>
body{margin:0;background:#17332e;color:#eef5ef;font:17px/1.5 "Segoe UI",system-ui,sans-serif}section{max-width:1100px;margin:auto;padding:20px 16px 34px}h1{font-size:30px;line-height:1.1;margin:0 0 12px}.w{border:2px solid #ffc4b0;padding:10px 14px}
ol{list-style:none;margin:18px 0 0;padding:0;display:grid;gap:22px;grid-template-columns:repeat(auto-fill,minmax(min(100%%,300px),1fr));counter-reset:n}li{counter-increment:n}li p{margin:8px 0 0}li p:before{content:counter(n) ". ";font-weight:700}svg{border-radius:3px}</style>%s</html>""" % (e(names[0].capitalize()), "".join(out)))
    print("Made %s. Look at it before you hand it over." % a[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
