# The build file

One JSON file per thing. `../examples/bird-feeder-sketch.json` is a sketch; `../examples/book-box.json` is a "make it".

```
{ "title": "", "version": "1", "units": "mm", "depth": "sketch | make it | package", "for": "one line: what it is",
  "sizes": {}, "parts": [], "checks": [], "walk": [] }
```

Units: mm, cm, m, in or ft, the same everywhere in the file. **x** runs left to right, **y** runs away from the person in front, **z** runs up. The ground is z = 0.

## sizes

```
"shelf_deep": {"name": "shelf depth", "v": 300, "from": "measured", "why": "deepest book on the shelf"}
"door_high":  {"v": "tall - 6"}                      a sum: leave out "from"
"floor_up":   {"v": null, "from": "undecided", "range": [750, 1000], "who": "you", "how": "tape a box to a wall and reach in"}
```

`why` is the reason for the value. `how` is the way anyone could check it again: what to measure and with what, or the page and table to look up. For a looked-up number, put the link in `why`.

| from | means | also give |
|---|---|---|
| `measured` | someone measured the real thing | `why`: what was measured, `how`: with what |
| `printed` | read from a label, data sheet or drawing | `why`: which one |
| `chosen` | the maker said this number, or saw it and said yes. "You pick" is not that | `why` |
| `suggested` | you picked a sensible value; the maker hasn't agreed yet | `why` |
| `guess` | nobody has checked | `range`, `how` to find out |
| `undecided` | nobody has picked; `v` may be null | `range`, `who` decides, `how` |

Change `suggested` to `chosen` only when the maker says yes. Use `guess` for a fact about the world that nobody has checked, such as how big their phone is. `name` is what the maker reads, so use plain words. For a count or an angle add `"unit": ""` or `"unit": "degrees"`, or it is shown in mm. `show` puts it on the drawing: `"front: left_side.right to right_side.left"` (views: front, side, top).

Sums may use + - * / ( ), other sizes, `min`, `max`, `abs`, `sqrt`, and the sides of parts: `shelf.left .right .front .back .bottom .top`, and `.w .d .h` for width, depth, height.

## parts

```
{"id": "shelf", "name": "shelf", "at": ["board + 1", 20, "floor.top + 195"], "size": ["inside_w - 2", "inside_d - 20", "board"],
 "material": "outdoor plywood", "get": "make | buy | have", "held_by": "two cleats"}
```

`get`: `buy` means it is still to be bought, `have` only if the maker said they have it. The page never says something was bought.

`at` is the left, front, bottom corner. **Place parts from each other** (`"floor.top"`), not with typed numbers, so one change moves everything it should.

Optional: `shape` (box, cylinder, cone, ball) with `axis` (x, y, z); `color` ("#a89a78"); `clear` (true: see through); `into` (list of parts it is meant to go inside, so an overlap is not reported); `group` (its name in the 3D model). `held_by` names what carries a part; if that isn't a part in this file it is listed as needed but not drawn.

## Words that keep up

Write numbers inside any wording as `{size}` and they update themselves: `"title": "{levels}-level rack"`, `"why": "leaves {gap} at each side"`. Sums work too: `{tall - board}`. Don't put a number in a title, name or reason any other way.

## not_drawn

`"not_drawn": ["four rubber feet, about 10 high: raise everything", "ceiling hook, into a joist"]`. Whatever the design needs that isn't a part here. It shows on the drawing and stays an open question. Better still, make it a part.

## checks

`{"say": "the door clears the roof", "test": "roof.bottom - door.top >= 2", "why": "it rubs without a gap"}`. `why` is what goes wrong if it fails; where the limit comes from a standard or a data sheet, name it there. One comparison each, with <, <=, >, >= or =. Write one for everything that must fit, clear, reach, line up or stay under a limit.

## open_up

`"open_up": {"front": ["front_wall"], "top": ["lid"]}` leaves parts out of one view so the drawing shows what is inside, and the title says so. Use it for anything that holds something. Sizes still cover the whole thing.

## walk

```
{"role": "use", "who": "a neighbour with a bag in one hand", "do": "Open the door and take a book",
 "look": ["door", "shelf"], "from": "front right above", "sizes": ["floor_up"], "ask": "Does the door stay open by itself?",
 "hide": ["roof"], "move": {"shelf": [0, -260, 0]}, "turn": {"part": "door", "axis": "z", "at": [2, 0, 0], "deg": -100},
 "person": {"at": [800, -380], "tall": 1700}}
```

`role`: make, use, care or wrong. `from`: any of front, back, left, right, above, below. `move` slides parts, `turn` swings one about a line through `at`. `person` stands a figure there for scale; put it beside the thing, not in front. After a walk, save the answer on the stop: `"found": "ok | problem | open", "note": "..."`.

## What the check says

- **PROBLEM**: fails as written, or two parts share the same space. **Tried** lists the smallest single changes that clear it and what each costs. It never offers to change a measured or printed size. A fix that needs two changes at once, or a different layout, is yours to find: try it with `name=number` and show the result.
- **COULD NOT READ**: a line it can't work out. Nothing that uses it was checked.
- **SETTLE FIRST**: the unsure sizes most things rest on.
- **DEPENDS**: true for part of an open range and false for the rest.
- **RESTS ON A GUESS**: true only if the guess is. Give the guess a range and it is tried at both ends instead.
- **ASK**, **LOOK**, **FITS**: still open; worth a look; compared and it works on paper.

It tries the two ends of each open range, not every value between. It treats every part as its plain outside shape.
