# AGENTS.md: how to build AsPrinted

Read this whole file before you touch anything. Then read `docs/SPEC.pdf`. If the two disagree, this
file wins. If the live rules at https://fly.io/hackmas/ disagree with either, the live rules win.

## 1. What you are building

AsPrinted opens old Microsoft Publisher files and proves each one still looks and reads the way it did.
Every `.pub` file carries two answer keys: a small picture of page one, and its own stored text. The agent
repairs the page, plain code checks it against both, and the file gets one of three stamps:
**Verified**, **Repaired** or **Needs your eyes**.

The engine in `engine/` already works. Your job is to put it on Fly.io Sprites, connect Box, give it a
page people can use, and prove all of it.

## 2. Rules that don't bend

1. **Never fake a result.** No sample data dressed up as real, no hard-coded scores, no "simulated" runs.
   If something isn't built, the page says so or doesn't show it.
2. **The AI never decides a stamp.** Only `engine/stamp.py` does. The model may suggest fonts, widths and
   nothing else, and `valid_plan()` throws away anything outside the list.
3. **Never open a `.pub` file on the keeper.** The keeper holds the connectors. Files are opened only on a
   bench fork that has no internet and no connectors.
4. **No secrets anywhere.** No key in code, logs, evidence, commits or screenshots. Connectors hold the
   keys. If you need a key and no connector fits, stop and ask Lino.
5. **Never touch an original.** Rescued files go to a new folder. Nothing is overwritten.
6. **Don't loosen a limit to make a file pass.** `engine/limits.json` is frozen once the first new file is
   scored. If a limit is wrong, write down why, change it, and rerun every proof.
7. **Doubt goes to the person.** When a check can't run, the stamp is Needs your eyes.
8. **Look things up.** Fly shipped Sprites 2 in December 2026, after most models were trained. Read
   `/.fly/AGENTS.md` on the Sprite and run `--help` before you write a Fly command. Never guess a flag.

## 3. Order of work

Do these in order. Don't start a step until the one before it has passed its gate.

| Step | Build | Gate |
|---|---|---|
| 0 | `sh scripts/hooks.sh`, `sh samples/get_samples.sh`, run EV-06 to EV-11 | All six pass where you are |
| 1 | Keeper, bench template, one fork, from inside Fly | A fork stamps `SampleNewsletter.pub` and is destroyed |
| 2 | Bench service with `/look` and `/repair` | EV-03, EV-04, EV-05 pass on the Sprite |
| 3 | Box in and out | EV-02, EV-12 pass on the Sprite |
| 4 | Public page with a live run | EV-01, EV-15 pass from a signed-out browser |
| 5 | Model suggestions | EV-11 passes on the Sprite. The model beats or ties the built-in search on the newsletter, or it is cut |
| 6 | New files, scored by a person first | EV-14 recorded, pass or fail |
| 7 | Search | EV-13 passes, or search is cut from the page |
| 8 | Rerun every proof on the Sprite, rebuild README, freeze | Nothing says Rehearsed |

Step 1 is the risky one. The spec gives three routes. Try them in order, spend at most two hours on each,
and record which one worked in `docs/DECISIONS.md` with the exact commands.

## 4. Evidence

`evidence/` is part of the product. A judge should be able to check any claim in under a minute.

- `evidence/claims.json` lists every claim we make. No claim goes on the page, in the post or in the form
  unless it is in this file.
- `scripts/record.py` runs a proof and saves the command, output, exit code, time, machine and commit. It
  is the only thing that writes `run.json`. **Never write or edit one by hand.**
- Record on the Sprite with `--where sprite`. A laptop run shows as "Rehearsed" and doesn't count.
- Screenshots and short clips go in the claim's folder, taken from the live page, uncropped, with the
  address bar showing. Pass them with `--attach` so their fingerprints are saved.
- Keep failures. `history.jsonl` is never trimmed. A fixed failure is a better story than a clean sheet.
- Before each commit, search the evidence for keys, emails and names. Remove private files, not results.
- Never save a real person's document as evidence without written permission.

```
python scripts/record.py EV-07 --where sprite -- python scripts/proofs.py EV-07
python scripts/scorecard.py
```

Write one proof script per claim in `scripts/`. A proof exits 0 only when the target is met and prints one
line that starts with `RESULT`.

## 5. README is built, never typed

`README.md` is built by `scripts/scorecard.py`. Never type into it. It holds the name, one sentence, the live
link, then the description of the app from `docs/about.md`, then the score, the table of claims with proof links,
and one command to check it. Failures are not listed in the README: they stay in each claim's
`history.jsonl` and on the live Proof page.

The description says what the app is, how it works, what the stamps mean, what the AI may do, what it runs on,
what it can't do yet, and where things are. Edit `docs/about.md` to change it. Stamp limits are written as
`{name}` and filled in from `engine/limits.json`, so they can't drift from the code. Any other number belongs in a
claim, not in the description.

It never holds badges, a roadmap, a table of contents or thanks.

If you want to claim something new, add a claim and prove it. The commit hook blocks a README that doesn't match
the evidence and the description.

## 6. Words

Everything a person can read must sound like a person wrote it: the page, buttons, errors, comments,
commits, the post and the form. `scripts/check_words.py` blocks the list in `scripts/banned_words.txt`.
Passing the check is the minimum.

- Say what happened, with a number. "106 words were missing. Now none are."
- Use the words a church secretary would use. Say "file", "page", "picture", "words on top of words".
  Don't say "document intelligence", "pipeline", "artifact" or "workflow" on the page.
- Short sentences. One idea each. No slogans, no groups of three for rhythm, no rhetorical questions.
- No em dashes, no emoji, no exclamation marks, no title case in headings.
- Don't praise the product. The scorecard does that.
- If a banned word is the honest word, such as a company's own product name, rewrite the sentence.
  Don't edit the list to get past it.
- Write errors as: what went wrong, what it means for the file, what to do next.

Commit messages: a title that starts with the part that changed, then a short plain line about what
changed for the product, under 70 characters in all, with about one change per commit. For example
`desk: add blind scoring for the new files` or `evidence: record EV-02 to EV-12 on the Sprite`. Parts
are words like site, desk, bench, keeper, engine, box, evidence, docs and scripts. Put any detail in the
body, after a blank line. No "enhance",
"refactor for clarity" or "comprehensive update". Never rename existing commits: the evidence points at
their IDs. Never commit code you haven't run.

## 7. How it looks

- Near-black background (#0B0C0E), warm white text (#ECE8DF), gold accent (#D9A441), monospace for
  numbers and labels (JetBrains Mono), a plain readable sans for sentences.
- Pages are white paper on a dark desk. The document is always the brightest thing on screen.
- Corner brackets around each page, drawn as printer's crop marks. This is the one decorative idea.
- Three stamps, each with its own word and shape as well as colour: Verified (green), Repaired (gold),
  Needs your eyes (red-orange).
- Never: purple or blue gradients, glass panels, glowing borders, sparkle icons, a hero with three
  feature cards, fake testimonials, invented logos, counters that count up, stock photos.
- It must work on a phone at 360 px wide. Check it there, not just in a resized window.

## 8. Code

- Python 3.12 or later. FastAPI, httpx, Jinja2 and SQLite on the keeper. Plain HTML and a little plain
  JavaScript. No front-end framework, no build step, no ORM.
- Small files named for what they do: `box.py`, `forks.py`, `jobs.py`. No `utils.py`, `helpers.py` or
  `manager.py`.
- A comment explains why, never what. Delete comments that repeat the code.
- No unused options, no "just in case" layers, no commented-out code, no TODO left at the freeze.
- Every outside call has a timeout and one clear error. Check that output files exist: LibreOffice can
  report success and write nothing.
- Don't copy code from other Hack-mas or Hacksgiving entries. The November winner's repo has no licence.

## 9. Stop and ask Lino when

- a step needs a card, a paid plan, a new account, a sign-in or a connector approval
- any route needs an organization-wide token placed on a Sprite
- a file belongs to a real person or group and you want to show it
- you are about to cut a claim from the scorecard
- anything would be posted, submitted or made public for the first time
- two hours have gone into one gate without progress

Ask one question at a time, with your recommendation first.

## 10. Finished means

- The live page works in a signed-out browser, on a phone, after the Sprite has been asleep.
- A stranger can press one button and watch a real file get stamped.
- Every claim on the page, in the post and in the form has a passing Sprite run in `evidence/`.
- `check_words.py` and `scorecard.py --check` are clean.
- `git log -p` holds no keys and no private files.
- No forks are left running, and spend limits are set on every Sprite.
