"""What a project took: money, the maker's time and counted tokens, line by line. It never estimates a token.

  python3 ledger.py ledger.md chat "wiring" usage.txt        a chat in Claude Code. usage.txt is the text its /usage screen shows
  python3 ledger.py ledger.md chat "first ideas" none        a chat in an app that shows no count. It's listed, and left out of the total
  python3 ledger.py ledger.md bench "drilling" 45m timed     the maker's own time, from a clock
  python3 ledger.py ledger.md bench "sorting" 1h20m about    the maker's own time, from memory
  python3 ledger.py ledger.md budget "parts" 40              what they want to spend at most. A new one replaces it
  python3 ledger.py ledger.md paid "wood screws" 6.48 receipt    what left their pocket, tax included. "about" if it's from memory
  python3 ledger.py ledger.md paid "screws, returned" -6.48 receipt   money that came back
  python3 ledger.py ledger.md plan "pine board" 12.98 label      not bought yet, price read off a label or a shop's page. "guess" if not
  python3 ledger.py ledger.md had "jam jar"                  already theirs, so it cost this project nothing
  python3 ledger.py ledger.md                                prints the breakdown. final.py --ledger puts it on the last page

Paid, planned and guessed money are never added together. Buying a planned thing under the same name takes it off the plan.
Write prices without the $ sign: the command line swallows it and the digit after it, so $12.98 would go in as 2.98. For another currency
put its sign on the budget, as in £40. One currency a project. Read back the line it prints before you go on.

The dollar figure on Claude Code's /usage screen is kept too, but only as what those tokens would cost at pay-as-you-go prices. Nobody on a
monthly plan pays it, so it's never added to the money spent.

Where real counts are (checked December 2026): Claude Code's /usage screen, under Session, which the maker opens and copies.
It counts a session from its start, so copy it again at the end and use the same name: the newer count replaces the older one.
It starts over after /clear. Regular chats, the phone app and Cowork on a personal plan show no token count for a chat.
Claude can't see its own use in a chat, so never fill one in from memory, from the length of the chat or from plan bars.
"""
import os, re, sys
from datetime import date

KINDS = ("input", "output", "cache read", "cache write")
SCALE = {"": 1, "k": 1e3, "m": 1e6, "b": 1e9}
num = lambda s: float(re.sub(r"[,\s]", "", s[0])) * SCALE[s[1].lower()]


def say(n):
    for u, v in (("M", 1e6), ("k", 1e3)):
        if n >= v:
            return ("%.1f" % (n / v)) + u
    return "%d" % n


clock = lambda v: "%d h %02d min" % divmod(v, 60) if v >= 60 else "%d min" % v


def minutes(s):
    m = re.fullmatch(r"\s*(?:(\d+)\s*h(?:ours?|rs?)?)?\s*(?:(\d+)\s*m(?:in(?:utes?)?)?)?\s*", s, re.I)
    return int(m[1] or 0) * 60 + int(m[2] or 0) if m and (m[1] or m[2]) else None


def money(s):
    """The currency sign and the amount in cents, or None."""
    m = re.fullmatch(r"\s*(-?)\s*([$€£¥]?)\s*(-?)(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?\s*", s)
    if not m:
        return None
    n = int(m[4].replace(",", "")) * 100 + int((m[5] or "0").ljust(2, "0"))
    return m[2], -n if m[1] or m[3] else n


cash = lambda c, sign="$": "%s%s%s.%02d" % ("-" if c < 0 else "", sign, format(abs(c) // 100, ","), abs(c) % 100)


def usage(text):
    """The models and counts on a /usage screen, or what's wrong with it."""
    rows, part = {}, text[text.lower().find("usage by model"):] if "usage by model" in text.lower() else ""
    for line in part.splitlines()[1:]:
        m = re.match(r"[\s│|]*([\w.\-\[\]@:/ ]+?):\s+(?=[\d.,]+\s*[kmb]?\s+input)(.*)", line, re.I)
        if not m:
            if rows and line.strip():
                break
            continue
        got = {k: re.search(r"([\d.,]+)\s*([kmb]?)\s+" + k, m[2], re.I) for k in KINDS}
        if not got["input"] or not got["output"]:
            return None, "the line for %s has no input or output count" % m[1]
        rows[m[1].strip()] = [num(got[k].groups()) if got[k] else 0 for k in KINDS]
    return (rows, "") if rows else (None, 'there is no "Usage by model" part in it. Copy the whole Session block from /usage')


def read(file):
    rows, bad = [], []
    for line in open(file, encoding="utf-8").read().splitlines() if os.path.exists(file) else []:
        m = re.match(r"(chat|bench|budget|paid|plan|had) ([^:]+): (.+)", line.strip())
        if m:
            rows.append([m[1], m[2], m[3]])
        elif re.match(r"(chat|bench|budget|paid|plan|had)\b", line.strip()):
            bad.append(line.strip())
    return rows, bad


def totals(rows):
    t = {"by": [], "blank": [], "sum": [0] * 4, "timed": 0, "about": 0, "bench": [], "bad": [], "budget": None, "paid": [], "plan": [], "had": [], "sign": "", "listed": 0, "unlisted": 0}
    for kind, name, rest in rows:
        if kind == "had":
            t["had"].append(name)
        elif kind in ("budget", "paid", "plan"):
            m = re.match(r"(\S+)(?: (receipt|about|label|guess))?(?: ;|$)", rest)
            v = money(m[1]) if m else None
            if v is None or v[0] and t["sign"] and v[0] != t["sign"] or m[2] not in {"budget": (None,), "paid": ("receipt", "about"), "plan": ("label", "guess")}[kind]:
                t["bad"].append(name)
                continue
            t["sign"] = t["sign"] or v[0]
            if kind == "budget":
                t["budget"] = v[1]
            else:
                t[kind].append((name, v[1], m[2]))
        elif kind == "bench":
            m = re.match(r"([\dhm ]+) (timed|about)\b", rest)
            v = minutes(m[1]) if m else None
            if v is None:
                t["bad"].append(name)
                continue
            t[m[2]] += v
            t["bench"].append((name, v, m[2]))
        elif rest.startswith("no count"):
            t["blank"].append(name)
        else:
            got = [sum(float(v) for v in re.findall(r"%s (\d+)" % k, rest)) for k in KINDS]
            if not got[0] and not got[1]:
                t["bad"].append(name)
                continue
            t["by"].append((name, got))
            m = re.search(r"at pay-as-you-go prices \$([\d.]+)", rest)
            t["listed"] += round(float(m[1]) * 100) if m else 0
            t["unlisted"] += not m
            t["sum"] = [a + b for a, b in zip(t["sum"], got)]
    return t


HOW = {"receipt": "from a receipt", "about": "from memory", "label": "price read, not bought yet", "guess": "a guess, not bought yet"}


def spent(t):
    """The money, as lines of name, amount and where it came from, and whether each is a total."""
    say, out = lambda c: cash(c, t["sign"] or "$"), []
    out += [(n, say(c), HOW[h], False) for n, c, h in t["paid"]]
    paid, sure = sum(c for _, c, _ in t["paid"]), sum(c for _, c, h in t["paid"] if h == "receipt")
    if t["paid"] or t["had"] or t["budget"] is not None:
        out.append(("Spent", say(paid), "all from receipts" if paid == sure and all(h == "receipt" for *_, h in t["paid"]) and t["paid"] else "%s of it from receipts" % say(sure) if t["paid"] else "nothing bought", True))
    if t["budget"] is not None:
        left = t["budget"] - paid
        out.append(("Left of the budget" if left >= 0 else "Over the budget by", say(abs(left)), "the budget is " + say(t["budget"]), True))
    out += [(n, say(c), HOW[h], False) for n, c, h in t["plan"]]
    for h, w in (("label", "Still to buy, prices read"), ("guess", "Still to buy, guessed")):
        if any(k == h for *_, k in t["plan"]):
            out.append((w, say(sum(c for _, c, k in t["plan"] if k == h)), "not in what's spent", True))
    return out


def tokens_at(t):
    if not t["listed"]:
        return ""
    return "At pay-as-you-go prices these tokens would be about %s%s, by Claude Code's own estimate. On a monthly plan nobody bills you that, so it isn't in the money spent." % (cash(t["listed"]), ", with some chats left out" if t["unlisted"] or t["blank"] else "")


def show(rows, bad):
    t = totals(rows)
    print("MONEY")
    for n, c, w, _ in spent(t):
        print("  %-26s %10s    %s" % (n, c, w))
    if t["had"]:
        print("  Already had, so no spend: " + ", ".join(t["had"]))
    if not spent(t):
        print("  nothing yet")
    print("TOKENS, copied from Claude Code's own count")
    for name, g in t["by"]:
        print("  %-26s %8s    %s" % (name, say(sum(g)), ", ".join("%s %s" % (say(v), k) for k, v in zip(KINDS, g) if v)))
    if t["by"]:
        print("  %-26s %8s%s" % ("Total" if not t["blank"] else "At least", say(sum(t["sum"])), "    rounded, as that screen shows them"))
        print("  Cache read is Claude going back over the same chat. It's most of the count and costs far less than new input.")
    if tokens_at(t):
        print("  " + tokens_at(t))
    for n in t["blank"]:
        print("  %-26s %8s    the app it ran in shows no count" % (n, "-"))
    if not t["by"] and not t["blank"]:
        print("  nothing yet")
    print("YOUR TIME")
    for name, v, how in t["bench"]:
        print("  %-26s %8s    %s" % (name, clock(v), "timed" if how == "timed" else "from memory"))
    if t["bench"]:
        print("  %-26s %8s    %s" % ("Total", clock(t["timed"] + t["about"]), "%s of it timed" % clock(t["timed"]) if t["about"] else "all timed"))
    else:
        print("  nothing yet")
    for b in bad + t["bad"]:
        print("  FIX: can't read this line, so it isn't counted: " + b)
    return 1 if bad or t["bad"] else 0


def main(a):
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    rows, bad = read(a[0])
    if len(a) > 1:
        if len(a) < (3 if a[1] == "had" else 4) or a[1] not in ("chat", "bench", "budget", "paid", "plan", "had"):
            print(__doc__)
            return 1
        name, day = re.sub(r"[:;`\n]", " ", a[2]).strip(), date.today().isoformat()
        if a[1] == "had":
            if ["had", name] not in [r[:2] for r in rows]:
                rows.append(["had", name, "no spend"])
        elif a[1] in ("budget", "paid", "plan"):
            how, may = a[4] if len(a) > 4 else "", {"budget": ("",), "paid": ("receipt", "about"), "plan": ("label", "guess")}[a[1]]
            v, sign = money(a[3]), totals(rows)["sign"]
            if v is None or how not in may:
                print("Not added. Write the price as 6.48, without the $ sign%s." % ("" if a[1] == "budget" else ', then "%s" or "%s"' % may))
                return 1
            if v[0] and sign and v[0] != sign:
                print("Not added: this ledger is in %s. Write what it came to in that, or keep a second ledger." % sign)
                return 1
            if a[1] == "budget":
                rows = [r for r in rows if r[0] != "budget"]
            else:
                rows = [r for r in rows if r[:2] != ["plan", name]]
            rows.append([a[1], name, cash(v[1], v[0] or sign or "$").replace(",", "") + (" " + how if how else "") + " ; " + day])
        elif a[1] == "bench":
            how = a[4] if len(a) > 4 else ""
            if minutes(a[3]) is None or how not in ("timed", "about"):
                print('Not added. Write the time as 45m or 1h20m, then "timed" if a clock ran, or "about" if it\'s from memory.')
                return 1
            rows.append(["bench", name, "%dm %s ; %s" % (minutes(a[3]), how, day)])
        else:
            if a[3] == "none":
                line = "no count ; the app doesn't show one ; " + day
            else:
                text = open(a[3], encoding="utf-8").read()
                got, why = usage(text)
                if not got:
                    print("Not added: " + why + ". Nothing was guessed.")
                    return 1
                line = " ; ".join("%s: %s" % (m, ", ".join("%s %d" % (k, v) for k, v in zip(KINDS, g))) for m, g in got.items()) + "".join(" ; at pay-as-you-go prices $" + q for q in re.findall(r"^\W*(?:estimated|total) cost:\s*\$([\d.]+)", text, re.M | re.I)[:1]) + " ; from /usage, " + day
            old = next((r for r in rows if r[:2] == ["chat", name]), None)
            if old and not old[2].startswith("no count") and a[3] != "none":
                was, now = totals([old])["sum"], totals([["chat", name, line]])["sum"]
                if sum(now) < sum(was):
                    print("Not added: this count is lower than the one already there, so it's a new session or /clear was used. Give it its own name.")
                    return 1
            if old:
                old[2] = line
            else:
                rows.append(["chat", name, line])
        with open(a[0], "w", encoding="utf-8") as f:
            f.write("# What this project took\n\nMade by ledger.py. Token counts are copied from Claude Code, never estimated. Paid, planned and guessed money are kept apart.\n\n```\n" + "\n".join("%s %s: %s" % tuple(r) for r in rows) + "\n```\n")
    return show(rows, bad)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
