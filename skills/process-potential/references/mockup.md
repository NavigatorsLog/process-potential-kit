# Inventory and mockups

Two files. The inventory says what the maker has. The ideas file builds things from it. `../examples/example-inventory.txt` and `../examples/example-ideas.json` work as they are; copy their shape.

## inventory.txt, one line a thing

```
have steel washer: about 25 ; made of steel ; size 30 x 30 x 2 guess +/- 1 ; weight 9 g guess ; good for: small steps of weight ; watch: slides off a tilted arm ; photo 3
```

- **How many** comes first. "about 25" is fine.
- **size** is width x depth x height in mm, then where it came from, then `+/-` how far off it could be. `measured`: by the maker. `printed`: a label or data sheet. `scaled`: worked out from a photo with something of known size in it, by `sizes.py`. `guess`: by eye. Scaled is still not measured, and the page marks it that way. Can't tell? `size not known`.
- **weight** in g or kg, with the same words. From a photo: rough volume times the material, marked `guess`.
- **good for** and **watch**: what it does well here, and what goes wrong with it (cracks, slips, melts, sharp).
- **danger**: only for what could badly hurt someone, such as anything with a wall plug or a lithium battery. The page keeps these in sight.
- **photo**: which photo it's in, so the maker can find it.

Leave a field out rather than make it up. The script lists what is missing.

## Sizes from a photo

`sizes.py` turns points in a photo into sizes. `../examples/example-photo.json` shows the file. Zoom in and read each point off the photo itself, not a small copy. It works out how the photo leans, allows for how high up a top edge is, and says how far off the answer could be. The photo mustn't be cropped. One real try so far, five parts on letter paper: the wrench and dropper sizes checked against a steel ruler came out 0 to 2 mm off. Don't just read a ruler lying beside a thick or round thing: a dropper 21 mm thick, shot from 21 cm up, read about 5 mm too long (145 against 140 measured by hand). Give its height as `up`.

In a computer test with made-up photos of a pile about 80 cm wide (points read closely, nobody has checked it on real ones), the typical error was:

| Beside the pile | From straight above | At a slant |
|---|---|---|
| tape or yardstick along two sides, in an L | 2 to 3% | 2 to 3% |
| sheet of paper in the middle | 2 to 3% | 2 to 3% |
| playing card in the middle | 3% | 10% |
| one ruler in front | 3% | 20% |

Points read less closely made the first two about 6 to 8%. Only trust it for things lying on the same surface as the reference.

## ideas.json

`title`, `look` (bench, gift, big or clear), `looks` (how an inventory thing is drawn, written once) and `ideas`. Each idea has `name`, `say` (one sentence on what it does), `risk` (what's most likely to go wrong), `try` (a try by hand, minutes, nothing cut), `warn` (a list), `use`, `parts` and `moves`.

**`use`** walks through one full use before anything is drawn: `rest`, `start`, `run`, `end`, `reset`, a sentence each. For each one: what holds, starts and stops whatever moves or is stored? If the answer needs a part, add the part. If only the maker can say, start it with `?` and the question, and ask them. For something that never moves, write one string: "nothing moves".

**`flows`** shows the energy: whatever drives the thing, moving along its path. A list, each with:
- `name`, `kind` (electric, water, air, steam, heat, fire, gravity, magnet, spring, push, grains, light, sound), `from` (what drives it; volts for electricity), `say` (what it does).
- `path`: points in the order it flows. A part's name is its middle, `[x, y, z]` is a fixed point, and `{"on": "arm", "at": [x, y, z]}` moves with that part (give the place at rest). Electricity runs from plus to minus and ends where it began.
- When: `"after"` a move is finished, `"during"` it, or `"until"` it starts, each by the move's name. None of them means all the time; for electricity with no switch, add `"always": true`. `off` says what holds it back.
- `danger`: what it could do to someone and what keeps it away from them. Needed for steam, heat, fire, and anything from a wall or over 24 volts.

The arrows show path and direction, never how much. `../examples/example-circuit-*` is a small battery circuit with a switch. Copy its shape for anything with wires.

Millimetres. **x** runs left to right, **y** away from you, **z** up. The table is z = 0.

**A part**: `use` (its inventory name) or `get` (still to find or buy, with `made`, `size` and `grams`), `name`, `at` (left, front, bottom corner), `held_by`, and `does` when its job isn't plain from looking: what would happen without it. It takes its size from the inventory. To lay it another way, give `size` with the same three numbers in another order. If it gets cut, give the new `size` and `"cut": true`.

- `shape`: box, cylinder, cone, ball (`half`), tray (an open box: `open` says which side), tube (`floor`), ring, gear (`teeth`), bracket, line (`from`, `to`, `thick`: wire, string, tube), or `pieces`: a list of shapes with `at` and `size` as fractions of the whole, for anything more. Round ones take `axis`.
- Also: `wall`, `color`, `clear`, `tilt` (`{"axis": "y", "deg": 20}`), `into` (names of parts it sits inside).
- **String and hanging things:** give a line `"tied": {"from": "arm", "to": "clip"}` and its ends follow those parts. It keeps its length, and goes slack when they come together. Give a part `"hangs": {"on": "arm", "at": [x, y, z]}` and it follows that point without turning, so leave it out of the move.
- `"apart": true`: something that stands on its own nearby, such as the mug or the thing being set off. It is left out of the balance sum.
- Two parts with the same name become "leg" and "leg 2" in `moves`.

**A move**: `name` (what the button says), `parts`, then a turn (`axis`, `at` a point on the hinge, `deg`) or `slide` ([x, y, z]). `feel` is smooth, slow or drop. `back` returns it by itself, `pause` waits first. The page fits everything in the picture by itself. If another side shows it better, give the idea `"view": {"turn": -40, "tip": 20}`, in degrees. "Play it all" runs them in order, and each stays where it ended. A move carries the ones after it, so list the arm before what turns on the arm.

## steps.txt, for building or testing

`python3 mockup.py inventory.txt ideas.json build.html steps.txt` puts the steps in the same page: one at a time, picture first, new parts in colour and the rest pale, with Front, Side and Top views that carry sizes. The top of `howto.py` has the format, and `../examples/example-steps.txt` and `../examples/example-circuit-steps.txt` work as they are. One small test, such as a homemade switch, is worth its own little ideas file. End with a step that names a move, so they see what should happen when it works.

Words such as "strip", "solder", "drill" or "meter" bring in a picture card with a button. The script lists each skill as OPEN with the question to ask. For a skill with no card, write a `skill` line, and draw it if you can. A card is general: say in the chat what in their own pile it applies to.

## The level

Each idea gets a level from 1 to 5 (Stroll, Trail, Climb, Ridge, Summit), printed as LEVEL and shown in the page with the five things it's counted from: parts, moving parts, what drives it, hand skills, and what's still unknown. The two hardest set it. In the page, tapping what would make it easier shows the level drop. The rules are in `level.py`. It isn't a warning and isn't about age: say any danger separately, at every level.

## What the script checks

It uses no more than the maker has, at the sizes they have, nothing overlaps at rest, nothing goes through the table, and it doesn't tip at rest or after a move. All of that rests on rough sizes and weights. ESTIMATE lines say what each move has to lift or tip, from the weights alone, allowing 30% for weights nobody has measured. Rubbing is left out, so say it's an estimate and give the try by hand. It can't tell whether anything is strong, safe or slides freely. FIX lines come first; OPEN lines are for you to say out loud.

Once the maker picks an idea, `carry.py` writes the start of the project file from these same two files, so no size is typed twice. Add the maker's own reason to `choice idea`, and drop lines that don't help. Run it again with the project file named, after any size changes.
