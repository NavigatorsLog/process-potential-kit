"""How hard an idea is to make, in five parts, and what would bring it down. mockup.py prints it and puts it in the page, final.py puts it on
the PDF. Nothing here is run by itself.

Each part runs from 1 to 5, counted from the files by the rules in the code below. The level is the average of the two
hardest, rounded down. A size nobody has measured counts for 3 at most, since every idea made from photos starts there. The cut-off points are our own judgment and no maker has tested them yet. It says how much there is to
get right, not how dangerous it is or what age it suits: warnings stay warnings at every level.
"""
import re

NAMES = ["", "Stroll", "Trail", "Climb", "Ridge", "Summit"]
SKILL = {"find wire in scrap": 2, "strip wire": 2, "join two wires": 2, "check it with a meter": 2, "drill a hole": 3, "solder a joint": 4,
         "sawing": 3, "sewing": 3, "crimping": 3, "filing": 2, "riveting": 4, "mixing epoxy": 3, "tapping a thread": 4, "welding": 5, "cutting with a knife": 2, "bending wire to a shape": 2, "tying a knot that holds": 2, "hot glue": 2}
DRIVE = {"gravity": 2, "push": 1, "spring": 2, "grains": 2, "light": 1, "sound": 1, "magnet": 2, "air": 3, "water": 3, "electric": 2, "heat": 4, "steam": 5, "fire": 5}
step = lambda n, cuts: 1 + sum(n > c for c in cuts)


def total(scores):
    a, b = sorted(scores, reverse=True)[:2]
    return (a + b) // 2


def rate(x):
    """`x` is an idea from mockup.py. Once howto.plan has read the steps, it carries the hand skills too."""
    own = [p for p in x["parts"] if not p.get("apart")]
    n = len({p["name"] for p in own})
    parts = {"name": "Parts", "score": step(n, (6, 12, 20, 35)), "why": "%d kind%s of part" % (n, "s" * (n != 1))}
    m = len(x["moves"])
    motion = {"name": "Moving parts", "score": min(5, 1 + m), "why": "%d moves, one after another" % m if m > 1 else "one move" if m else "nothing moves"}
    kinds = {f["kind"] for f in x.get("flows", [])}
    big = max(sorted(kinds), key=lambda k: DRIVE[k], default=None)
    wall = any(re.search(r"\b(wall|mains|outlet|socket)\b", f["from"], re.I) for f in x.get("flows", []))
    drive = {"name": "What drives it", "score": 5 if wall else min(5, DRIVE[big] + (len(kinds) > 3)) if big else 1,
             "why": "the wall socket" if wall else {"electric": "a battery circuit", "push": "a hand", "gravity": "weight", "grains": "falling grains"}.get(big, big or "nothing drawn")}
    known, skill = bool(x.get("steps")), {k: SKILL.get(k, 3) for k in x.get("hands", [])}
    hardest = max(skill, key=skill.get, default=None)
    hands = {"name": "Hand skills", "score": min(5, skill[hardest] + (len(skill) > 3)) if skill else 1, "why": ", ".join(skill) or ("nothing special" if known else "not known until the steps are written")}
    solid = [p for p in own if p["shape"] != "line"]
    guess = list(dict.fromkeys(p["name"] for p in solid if p["guess"]))
    unknown = {"name": "Still unknown", "score": step(sum(bool(p["guess"]) for p in solid) / max(len(solid), 1), (0, .5)),
               "why": "%d of %d parts not measured yet" % (sum(bool(p["guess"]) for p in solid), len(solid)) if guess else "every part measured"}
    ways = []                                           # only changes whose effect can be counted
    if guess:
        ways.append({"do": "Measure " + ", ".join(guess), "stat": 4, "to": 1})
    if hardest and skill[hardest] > 2:
        rest = [v for k, v in skill.items() if k != hardest]
        ways.append({"do": "Practise “%s” on scrap until it's easy, or find another way" % hardest, "stat": 3, "to": min(5, max(rest) + (len(rest) > 3)) if rest else 1})
    if m > 1:
        ways.append({"do": "Do “%s” by hand in the first version" % x["moves"][-1]["name"], "stat": 1, "to": motion["score"] - 1})
    stats = [parts, motion, drive, hands, unknown]
    n = total([s["score"] for s in stats])
    return {"level": n, "name": NAMES[n], "names": NAMES, "known": known, "stats": stats, "set_by": [s["name"] for s in sorted(stats, key=lambda s: -s["score"])[:2]], "easier": ways}


def words(r):
    return "%d of 5, %s%s. Set by: %s" % (r["level"], r["name"], "" if r["known"] else ", so far: the steps can still raise it", " and ".join("%s (%s)" % (n.lower(), next(s["why"] for s in r["stats"] if s["name"] == n)) for n in r["set_by"]))
