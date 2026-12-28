"""From one project file to a check report, a drawing sheet and a 3D walkthrough.

  python3 draw.py project.txt [output-folder] [stops.json]

It reads the project file the same way the maker's map does (this needs node), names any line
the map couldn't use, writes build.json from it, then runs build.py on that. build.json is made
again every time, so change the project file, never build.json. stops.json is optional: a list of
walkthrough stops, as walkthrough.md and build-file.md describe.
"""
import json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
READ = """const M=require(process.argv[1]),fs=require('fs'),raw=fs.readFileSync(process.argv[2],'utf8');
const n=t=>{const m=M.readMap(t);return m.items.size?m.bad.length+M.judge(m).S.err.length:1e9};
const L=M.loosen(raw);let t=raw;if(n(raw)&&L!=null&&n(L)<n(raw))t=L;
const m=M.readMap(t);if(!m.items.size){console.log('{}');process.exit()}
const S=M.judge(m).S;console.log(JSON.stringify({things:m.items.size,bad:[...m.bad,...S.err],parts:m.d.parts.length,danger:[...m.items.values()].filter(i=>i.kind==='note'&&/^danger\\b/i.test(i.name)&&!m.gone.has(i.name)).map(i=>i.name.replace(/^danger\\s*/i,'')+': '+i.value),inside:[...m.items.values()].filter(i=>i.kind==='note'&&/^inside /.test(i.name)).map(i=>[i.name.slice(7),i.value.toLowerCase().split('|').map(s=>s.trim())]),build:M.toBuild(m)}))"""


def main(a):
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    out = a[1] if len(a) > 1 else "."
    os.makedirs(out, exist_ok=True)
    if not shutil.which("node"):
        print("node isn't here, so the project file can't be read by this script. Write build.json by hand "
              "from it (see build-file.md) and run: python3 build.py check build.json")
        return 1
    r = subprocess.run(["node", "-e", READ, os.path.join(HERE, "map-core.js"), a[0]], capture_output=True, text=True)
    if r.returncode:
        print("The project file couldn't be read:\n" + r.stderr[-600:])
        return 1
    d = json.loads(r.stdout)
    if not d:
        print("No project lines found in that file. It needs the code block that starts with 'thing:'.")
        return 1
    print("The map reads %d things from this file." % d["things"])
    for b in d["bad"]:
        print("  FIX THIS LINE: " + b)
    if not d["parts"]:
        print("It has no parts, so there is nothing to draw. The map still works.")
        return 0
    for w in d["danger"]:
        print("  WARNING to keep beside every picture: " + w)
    b = d["build"]
    b["not_drawn"] = [x for x in b["not_drawn"] if not x.startswith("choice: ")]
    ids = {p["name"]: p["id"] for p in b["parts"]}
    for p in b["parts"]:                       # "note inside bag clip: mug" says that one goes in the other
        into = [ids[y] for x, ys in d["inside"] if x == p["name"] for y in ys if y in ids]
        if into:
            p["into"] = into
    if len(a) > 2:
        b["walk"] = json.load(open(a[2], encoding="utf-8"))
    f = os.path.join(out, "build.json")
    with open(f, "w", encoding="utf-8") as h:
        json.dump(b, h, indent=1, ensure_ascii=False)
    build = os.path.join(HERE, "build.py")
    subprocess.run([sys.executable, build, "check", f])
    subprocess.run([sys.executable, build, "draw", f, os.path.join(out, "drawing.html")])
    if b["walk"]:
        subprocess.run([sys.executable, build, "walk", f, os.path.join(out, "walkthrough.html")])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
