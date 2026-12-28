# Process Potential Kit

**The idea has been in your head long enough.** Show Claude your parts and tell it what you want to make. You get 3D mockups you can play with, steps in pictures, and a plan you can build from.

![A tea timer made from kitchen drawer parts, as a 3D mockup you can turn and play](images/tea-timer.jpg)

## What you can do with it

- **Find out what you've got.** Photograph a pile of parts with a sheet of printer paper in the middle. Each useful thing gets a size, what it's good for and what to watch.
- **See ideas before you pick one.** Two or three designs in 3D, made from your own parts, that work in different ways. Turn them, play them, tap a part.
- **Try the shakiest part first.** A quick test by hand, before you cut a board or spend a dollar.
- **Build from pictures.** One step at a time, showing where the electricity, water or falling weight goes and what holds it back. If a step needs a skill you haven't tried, ask to see it.
- **Shop from the aisle.** Photograph the shelf, get a pick for each need and a running total, then swap products and watch the design change.
- **Finish with a page you can hand over.** One PDF with the picture, the dangers, the parts, the sizes and where each came from, and the steps.
- **Pick it up later.** The project lives in small Markdown files that belong to you. They open in Obsidian or any text editor.

![A battery light in the step by step view, with the path of the electricity drawn on it](images/card-switch.jpg)

## Add it to Claude

You need code execution turned on (Settings, then Capabilities).

**On claude.ai or in the desktop app:** open Customize, then Plugins. Choose Add, then Add marketplace, and enter `NavigatorsLog/process-potential-kit`. Then install Process Potential Kit from the list. It's saved to your account, so it also works in your chats on your phone.

**Then start a brand-new chat.** A chat that was already open, or one opened in the first few minutes, may not have the kit yet. Just tell Claude what you want to make, in your own words. You don't need a command. If Claude says `/process-potential` isn't installed, wait a few minutes and start another new chat.

**In Claude Code:**

```
/plugin marketplace add NavigatorsLog/process-potential-kit
/plugin install process-potential-kit@navigators-log
```

Then run `/reload-plugins`, or start a new session.

This kit contains Python scripts, and it isn't in Claude's plugin directory. Anthropic hasn't reviewed it. Every script is readable here, so look before you install, as with anything you add from GitHub. On a work account, an owner may need to allow it.

There is also a guide edition without scripts, called Process Potential. Use one or the other, so Claude doesn't have to pick between them.

## Three to try

1. Attach a photo of your parts and say: **"What have I got here, and what could I make from it for my desk?"**
2. **"I want a stand for the plants on my rented balcony. One weekend, $30. Show me two or three ideas in 3D that work in different ways."**
3. **"I've never stripped a wire. Can you show me with pictures?"**

Building with your kid? You run the chat and pick the project. Process Potential is for adults, and the difficulty level it shows isn't an age or safety rating.

## Before you build

The sizes, drawings and steps are made by AI, and AI can be wrong. Check them yourself, and get a qualified person where the work needs one. Don't use Process Potential for house wiring, gas, pressure vessels, large batteries, anything that holds people up, vehicle brakes or steering, medical devices, or anything else where a mistake could badly hurt someone. It isn't professional advice and it can't approve or certify anything. The full [terms of use](TERMS.md) apply when you use it.

## What it runs, sends and fetches

- **Runs:** the Python scripts in `skills/process-potential/scripts/`, when Claude needs one. They read the photos and project files you give them and write pages, pictures, PDFs and text files into your working folder. Some of them start Node.js, `pdftotext` or `pdftoppm` on the same machine, or another script in that folder. In Claude Code they run on your computer, and it asks your permission as usual.
- **Sends:** nothing. The scripts make no network calls. There is no account, tracking or analytics, and nothing goes to Navigator's Log. What you type and attach goes to Anthropic through your own Claude account, as in any chat.
- **Fetches:** nothing by itself. The scripts use the free Python packages Pillow, NumPy and ReportLab. If one is missing, Claude may offer to install it from PyPI with `pip`. Claude may also use its own web search to look up a part.
- **Stores:** only the files you see. The pages work offline. The shopping page remembers your choices in your own browser.

More in the [privacy note](PRIVACY.md).

## What it needs

Code execution turned on in Claude (Settings, then Capabilities). Without it, Claude can still talk the project through and draw simple pictures, but the 3D pages, checks and PDFs won't run.

## Help and safety reports

Open an issue at [github.com/NavigatorsLog/process-potential-kit/issues](https://github.com/NavigatorsLog/process-potential-kit/issues). Issues are public, so leave out photos of people, addresses and anything private.

## License

See [LICENSE](LICENSE). What you design and build is yours, and you may sell it. The lettering in `scripts/fonts-*.css` belongs to its own authors under the SIL Open Font License; see [third-party](third-party/).

Built by Navigator's Log. Works with Claude. Independent of Anthropic, which makes Claude.
