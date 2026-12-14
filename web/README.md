# web

The Sovittu frontend: the year-in-decisions story, the explorer and the review page.

Preact, TypeScript, Tailwind CSS and Vite. No outside requests: fonts and images are bundled.

## Run it

```bash
pnpm install
pnpm dev          # http://localhost:5317, uses the sample company
```

Open a card directly with `?card=5`. Add `?autoplay=1` to play through, `?festive=0` to turn off the holiday touches.

Wide, landscape windows get the desktop design (1440×900). Narrow or tall ones get the phone design (390×844). Force one with `?view=desk` or `?view=phone`.

## Using the story

- Items on a card open their details: a decision, a month, a scope, a channel, a commitments bar. Click or tap one, or use Tab and Enter. Poster numbers on the last card go to the card that explains them.
- On the phone story, swipe to move, or tap an empty spot: the right side for the next card, the left side for the one before.
- On the desktop board, use the ‹ and › buttons at the top right. Clicking the card itself never moves it on.
- Arrow keys move on both.
- **Sources** lists the decisions, commitments and Slack messages behind the card's numbers.
- Play moves through the cards on a timer. A ring around the button fills until the next card. Space plays or pauses. Press and hold a card to pause.
- Skip goes to the last card.
- The two-colour button at the top right opens seven colour dots, so you can change colour while you look. Play pauses while they are open. On phones, Sources is a list icon, and the last card has its dots in the share box.
- On the last card, **Share safe version** shows the share image first. It holds only the eight poster numbers: no names, decisions, messages or channel names. Nothing is saved until you press Save or Share.
- Seven colour dots in that box change the story and the share image together. The report remembers the choice. The last one, "Synapse", also changes the font and the slide backgrounds.
- With "reduce motion" turned on in the system, cards show their end state at once.

With the Python backend running on port 7337, start the dev server with `VITE_DEV_API=1 pnpm dev` and it will read `/api/report` instead.

## Three outputs from one codebase

| Command | Output | What it is |
|---|---|---|
| `pnpm build:app` | `dist/app/` | The app the backend serves (`sovittu review`). Reads `/api/report`. |
| `pnpm build:report` | `dist/report/report.html` | One offline file. The backend puts the report JSON inside it. |
| `VITE_DEMO=1 vite build --outDir dist/demo` | `dist/demo/` | The public demo. Sample company only, no backend. |

The report page has a Content Security Policy that blocks every network request. The sample is never bundled into it.

### How the backend fills in the report

`report.html` has an empty slot:

```html
<script type="application/json" id="sovittu-data">null</script>
```

`sovittu audit` and `sovittu review` write it as `sovittu-report/story.html`, from the copy in `src/sovittu/web/story.html`. After changing the frontend, run `pnpm build:sovittu` to refresh that copy and commit it. Replace `null` with the report JSON. Escape every `<` as `<` first, so text from Slack can't close the tag. `scripts/embed-report.ts` does exactly this and is the reference:

```bash
node scripts/embed-report.ts fixtures/sample-report.json out.html
```

## The data contract

`src/contract/report.ts` is the shape of one report. It follows `docs/report.md`.

- Every number the UI shows comes from `metrics`, computed by the backend. The frontend only formats.
- No people: no names, counts or scores per person.
- "No evidence found" is its own state, never a failure.

The types are written by hand to match what `src/sovittu/outputs/web_report.py` writes. `tests/test_short_forms.py` checks that their length limits agree with the Python side.

`fixtures/sample-report.json` is a made-up company ("Northwind"). Rebuild it with `node scripts/make-sample.ts`.

## Where things are

```
src/
  contract/report.ts   the report shape
  data/load.ts         finds the report: in the page, then the API, then the sample
  config.ts            API address (VITE_API_BASE) and demo switch (VITE_DEMO)
  story/
    Story.tsx          the player: picks the design, moves between cards, timer, scaling
    model.ts           report -> what each card shows
    sources.ts         report -> what each card counted, and what a clicked item holds
    open.ts            marks a card item as clickable; the player handles the click
    share.ts           draws the share image on a canvas; save, share, copy
    colours.ts, .css   the seven colour sets. Cards use var(--c-…), never a typed colour
    synapse.css        what the Synapse set changes besides colour: font and backgrounds
    ColourDots.tsx     the dots, in the player's controls and the share box
    detail/            the box that opens over the story
      Records.tsx        a list of decisions or commitments, and the one picked
      Pass.tsx           its summary, as a boarding pass or a ticket
      Thread.tsx         its messages, the way Slack shows them
      said.ts, quote.ts  the messages in order, each read into name and text
      Lists.tsx          the channels read and the poster's numbers
      Share.tsx          the share image
    cards/c00–c13.tsx  phone cards, ported from the design
    desk/c00–c13.tsx   desktop cards, ported from the desktop design
    story.css          phone card styles and animations, scoped to .wrapped
    desk.css           desktop card styles and animations, scoped to .wrapped-d
    player.css         the player's controls
```

## The cards

| # | Card | Report view |
|---|---|---|
| 00 | Title: your year in decisions, messages read, names hidden | Input counts |
| 01 | You made N decisions | Decisions made |
| 02 | Your rhythm (calendar) | Decisions by day |
| 03 | What filled your year | Decisions by scope |
| 04 | Evidence it happened | Execution evidence |
| 05 | Clearest trail | One decision with evidence, never reopened |
| 06 | On repeat | Reopened most |
| 07 | Biggest possible clash | Potential conflicts |
| 08 | All possible clashes | Potential conflicts |
| 09 | Still open | Open decisions, oldest open |
| 10 | Commitments | Commitments made |
| 11 | Three to settle | Three to settle |
| 12 | Next | Review and cards. Export to Synapse is planned |
| 13 | Poster | Summary, share image, sources |

To make something on a card clickable, give its item in `model.ts` an `open` value (a key and a label for screen readers). Then add `{...opens(item.open)}` to the element. Do it on both the phone card and the desktop card. `detailSources()` in `sources.ts` turns the key into what the detail box shows:

| Key | Opens |
|---|---|
| `d:<id>` | One decision: evidence, reopenings and Slack messages |
| `r:<id>:<n>` | The decision, at the message that reopened it |
| `scope:<scope>`, `q:<quarter>:<scope>` | A scope's decisions, for the year or one quarter |
| `ch:<channel>` | Decisions first seen in a channel |
| `month:<0-11>`, `day:<date>`, `wd:<0-6>` | Decisions by month, day or weekday |
| `c:<all, found, none, contrary, overdue>` | Commitments |
| `card:<n>` | Moves to that card instead of opening the box |

## Checks

```bash
pnpm typecheck
pnpm test
```
