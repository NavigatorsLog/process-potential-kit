# Quality checks

Sort every check by who can answer it, and never let one stand in for another.

## 1. A script can prove

Only that numbers written down agree with each other.
- `build.py check`: sums, clearances, overlaps between plain shapes, what rests on a guess.
- `build.py match`: outside sizes in the 3D model against the file.
- `build.py diff`: what a change moved.
- `crosscheck.py`: holes, fasteners, bends and quantities across drawing, DXF, STEP and parts list.
- 3D Builds' own checks: parts overlapping through their movement.

**Show that a check can fail.** For a package, put one deliberate mistake into a copy, such as a shelf 4 mm too wide, and see it caught. If it isn't, the check is worth nothing. Throw the copy away.

## 2. Claude can judge, by looking

Look at the finished picture, not only the data. Say what you looked at.
- [ ] Every part is there, the right way up, touching what holds it.
- [ ] Every label is readable, whole, and points at the right thing.
- [ ] The views show the same object. Nothing in one is missing from another.
- [ ] A size printed twice reads the same in both places. Do the sum; don't judge by eye.
- [ ] Guesses and undecided things look different from settled ones.
- [ ] What is not shown is listed.
- [ ] Title, version, units and "no qualified person has checked it" are there.
- [ ] Someone who can't see the picture can get the same facts from the text.
- [ ] It could be put together in the order drawn.

**For a package, also**
- [ ] Each sheet serves a named decision and can be read at the size it will be seen.
- [ ] Every line, wire or route that leaves a sheet says where it arrives, and the other sheet agrees.
- [ ] Every part has one name everywhere, and the parts list has every part.
- [ ] All sheets, models and pages name the same version. Old ones are marked replaced.
- [ ] Every size says where it came from and how to check it again. The drawing's size table has no "not said".
- [ ] Every check says why it matters and where its limit came from.
- [ ] Someone else can save the file from the drawing page, run the check and get the same mark.
- [ ] Every open item has an owner and what would settle it.
- [ ] List what should be covered *before* reviewing, then tick it off. A review of what happens to be there never finds what is missing.
- [ ] A second look by a fresh chat that gets the current files and the checklist, but not your findings. One reviewer misses things. An out-of-date file wastes the review.

## 3. Only a person can say

| If it involves | Ask | For example |
|---|---|---|
| holding a person up, height, a load overhead | structural engineer | "Is this post and footing enough for this wind and someone leaning on it?" |
| mains power, big batteries | electrician or electrical engineer | "Is this fuse right for this wire and load?" |
| gas, pressure, heat, fire | licensed specialist or fire authority | "What must stop this overheating?" |
| food, water, skin contact | food safety or materials specialist | "Is this plastic fine for this use?" |
| permits, boundaries, public places | local authority | "Do I need permission for this here?" |
| parts made by a shop | the shop | "Can you hold this fit, and is this hole too near the bend?" |
| comfort, feel, looks | the maker, at full size in cardboard | "Can you reach the back?" |

Prepare the question, the drawing and the numbers for them. Their answer goes in the file with who said it and when. "Someone looked at it" isn't approval.

## Something not decided yet

It may be on a drawing only if it can't be mistaken for a decision. Say what is needed and why, the likely range and where that came from, who decides, and what changes when it is settled. Any sum that uses it carries the range too.

## Reporting on a drawing someone gave you

1. Start with what you read, what you couldn't, and the finding that matters most. If you didn't read every sheet, say so first.
2. Three groups, worst first: **Fix before you buy or build**, **Ask someone**, **Tidy up**. Leave out empty ones.
3. Each finding: where it is, the two values that disagree or the thing that is missing, why it matters, the likeliest fix, and how anyone can see it for themselves.
4. End with what was not checked. If a script wasn't run, say so.

Keep it honest:
- Before saying two values disagree, read the headings and notes on both. They may measure different things, or the sheet may already explain it.
- Look at the page image before reporting a misprint. Text pulled out of a PDF gets scrambled.
- 12.67 and 12.7 agree. A count that is off by one does not.
- Don't report what the drawing already says is open.
- "The drawing is wrong" and "the drawing doesn't say" are different. Keep them apart.
- Never invent a value, a source or a sheet number.
- If a record you need is missing, the answer is "can't tell", not "fine".

If `crosscheck.py` says CHECK, that is a question, not an error. NOT CHECKED goes in the last part. AGREE covers only what that row says.
