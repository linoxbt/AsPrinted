# AsPrinted

Opens old Microsoft Publisher files and proves each one still looks and reads the way it did.

**[Try it live](https://http--keeper--default--lino-62.sprites.app/)**

## What it is

Microsoft has retired Publisher. Churches, schools and clubs still have years of newsletters, flyers and
bulletins saved as `.pub` files. LibreOffice can open most of them, but on a busy page the words land on top of
each other, text boxes slide out of place, and some words go missing. A file can look fine at a glance and still
have lost a table.

AsPrinted takes a `.pub` file, converts it, repairs what broke and then checks the result. Each file comes back
with one of three stamps, a PDF, a copy you can still edit, and a receipt with every number behind the stamp.
The original is never changed.

![Page one of a school newsletter. Left: LibreOffice on its own, with words on top of words. Right: after AsPrinted, stamped Repaired.](docs/post-before-after.png)

## Two answer keys inside every file

Every Publisher file carries two records of how it looked when it was last saved:

- **A small picture of page one.** Publisher saves it inside the file.
- **The file's own text.** Every word on every page is stored apart from the layout.

AsPrinted measures the converted page against both. The picture shows whether page one is laid out the way it
was. The stored text shows whether any word went missing, on any page. That gives plain code something real to
check against, so nobody has to guess whether a page looks right.

## What happens to a file

1. A file arrives at the keeper: a sample picked on the public page, a file you upload on your own desk, or a file
   in the `AsPrinted/Inbox` folder in Box. Every night at 02:17 UTC the keeper looks in that folder and rescues each
   new file. It remembers finished files by their Box id and fingerprint, so none runs twice.
2. The keeper starts a fresh copy of the bench computer for this one file. That copy has no internet and no access
   to any account. The keeper itself never opens a `.pub` file.
3. On the copy, LibreOffice converts the file. The bench reads the saved picture and the stored text and measures
   the plain conversion: how closely page one matches the picture, how many words sit on top of other words or
   behind a picture, and how many stored words are missing.
4. If a check fails, the bench tries repairs. A file often asks for fonts the computer doesn't have, so it tries
   stand-in fonts at different widths. It stops at the first try that passes every check.
5. `engine/stamp.py` gives the stamp. The copy of the bench is then destroyed.
6. The keeper keeps the PDF, the editable copy and the receipt. For a file from Box, it saves them to
   `AsPrinted/Rescued/<file name>/` and leaves the original where it was.

## The three stamps

- **Verified.** The plain conversion passed every check. Nothing needed fixing.
- **Repaired.** The plain conversion failed, and a repair passed every check.
- **Needs your eyes.** No try passed, or a check could not run. The stamp lists the reasons, so a person knows
  what to look at. When in doubt, the file goes to a person.

A page passes when all of these hold. The numbers are read from `engine/limits.json` each time this file is built:

- Page one matches the saved picture at 0.84 or better, and no area of it matches below 0.5.
- At least 1.0% of the saved picture is ink, so a blank picture can't pass for a match.
- No words sit on top of other words for Verified, and at most 2.0% for Repaired.
- At most 2.0% of the words sit behind a picture.
- At most 0.5% of the stored words are missing.

The limits were set on the 21 public sample files and frozen before any new file was scored.

## What the AI is allowed to do

The AI never decides a stamp. Only `engine/stamp.py` does, and no model output reaches it.

When the built-in font search ends in Needs your eyes and the file is missing fonts, the keeper asks Claude,
through the Anthropic connector, for up to four font plans. Claude sees the saved picture and the plain page,
never the `.pub` file. Its answer may name only the missing fonts, fonts the bench has, and widths from 60% to
130%. The bench checks every plan with `valid_plan()` and the same limits, and throws away anything else. On the
one file it was tested on, the model did not beat the built-in search. That result is written down in
`docs/DECISIONS.md`.

Fonts that worked on a Repaired file are remembered and tried on the next file that is missing them.

## Try it

[`docs/demo.mp4`](docs/demo.mp4) is an 86-second narrated recording of a real run on the live page, signed out.

Open the [live page](https://http--keeper--default--lino-62.sprites.app/), press Open the app, pick
`SampleNewsletter.pub` and press Stamp this file. You watch a real copy of the bench start, check the file and be
destroyed. Then you can open the pictures, the PDF and the editable copy. The public page takes only the public
sample files, up to 120 runs a day. Your own files go through the desk, which is behind Fly's sign-in.

Search finds a rescued sample page by the words on it. Only sample pages are added. Your own files never are.

## What it runs on

- **The keeper**, a Fly.io Sprite. It serves the public page and the desk, holds the connectors for Box, Anthropic
  and Pinecone, keeps the runs in SQLite, and starts a copy of the bench for each file. Python with FastAPI and
  Jinja2, plain HTML and a little JavaScript.
- **The bench**, a second Sprite with LibreOffice, the engine and a small service that answers `/look` and
  `/repair`. It is saved as a checkpoint, and each file gets its own fork of that checkpoint.
- **Box** for the Inbox and the rescued files, **Pinecone** for search, and **Claude** for font suggestions. All
  three go through Sprites connectors, so no key is stored on either computer.

## What it can't do yet

- Only page one has a saved picture. Later pages are checked by their words and their overlaps, not by layout.
- On the new files scored blind by a person (EV-14 below), no bad page was stamped Verified. But every page the
  person called good was flagged Needs your eyes too. Most of the new files were small test pages with an almost
  blank saved picture, or newer files whose stored text the engine can't read yet.
- A file LibreOffice can't open at all gets no page, and it comes back Needs your eyes.

## Where things are

- `engine/`: converting, measuring, repairing, and `stamp.py` with `limits.json`.
- `bench/`: the service that runs on each fork.
- `keeper/`: the public page, the desk, Box, search, the model's suggestions, and starting and destroying forks.
- `scripts/`: one proof per claim, `record.py`, which saves each run, and `scorecard.py`, which writes this file.
- `evidence/`: every proof run, passed and failed, with the command, output, time, machine and commit.
- `docs/`: decisions and why, the new files and where they came from, the post, and old and new commit IDs.

## Score: 15 of 15 proven

| Claim | Target | Result | Proof |
|---|---|---|---|
| The agent runs on a Fly.io Sprite and its page is public | Page loads with no sign-in | **Pass**: Page loaded with no sign-in: HTTP 200 from http--keeper--default--lino-62.sprites.app | [2026-12-29, on the Sprite](evidence/EV-01/output.txt) |
| It reaches Box through a Sprites connector and holds no key | Connector answers, 0 secrets found on the Sprite | **Pass**: Box answered 200 through the connector. 0 secrets found in 61,435 files, apart from 20 example keys in software that came with the Sprite image | [2026-12-29, on the Sprite](evidence/EV-02/output.txt) |
| Each file opens in its own fork, which is destroyed after | 0 forks left after a run | **Pass**: 0 forks before, 1 during (bench-job-1229-215121-66ec), 0 after. Stamp: Repaired | [2026-12-29, on the Sprite](evidence/EV-03/output.txt) |
| The fork that opens files has no internet | Every outside request fails | **Pass**: 5 of 5 outside requests failed from a fresh fork | [2026-12-29, on the Sprite](evidence/EV-04/output.txt) |
| The fork that opens files can't use any connector | 0 connectors allowed | **Pass**: 0 connectors allowed on a fresh fork, while the keeper has 3 | [2026-12-29, on the Sprite](evidence/EV-05/output.txt) |
| All 21 public sample files get a stamp and a reason | 21 of 21 | **Pass**: 21 of 21 stamped: 9 Verified, 2 Repaired, 10 Needs your eyes | [2026-12-29, on the Sprite](evidence/EV-06/output.txt) |
| The broken four-page newsletter is repaired | Stamp is Repaired | **Pass**: Repaired. Match 0.772 to 0.873, colliding words 42.7% to 0.0% | [2026-12-29, on the Sprite](evidence/EV-07/output.txt) |
| The repair loses no words | 0 of 1,614 lost | **Pass**: Lost words 98 to 0 of 1,614 | [2026-12-29, on the Sprite](evidence/EV-08/output.txt) |
| A wrong page is turned away | Match under 0.50 | **Pass**: Highest wrong-page match 0.142 | [2026-12-29, on the Sprite](evidence/EV-09/output.txt) |
| A table that vanished in conversion is caught | Both files flagged | **Pass**: Sample98.pub: 16 words missing, Needs your eyes; Sample2000.pub: 16 words missing, Needs your eyes | [2026-12-29, on the Sprite](evidence/EV-10/output.txt) |
| The AI can't hand out a stamp or run an unlisted repair | All bad plans refused | **Pass**: 8 of 8 bad plans refused | [2026-12-29, on the Sprite](evidence/EV-11/output.txt) |
| The PDF, editable copy and receipt land in Box, and the original is unchanged | Same fingerprint before and after | **Pass**: Original fingerprint same before and after (dd5ef2205462). Saved 3 files to AsPrinted/Rescued/SampleNewsletter (11). Stamp: Repaired | [2026-12-29, on the Sprite](evidence/EV-12/output.txt) |
| Search finds a rescued page by what it says | Right page in the top 3 | **Pass**: 2 of 2 pages of SampleNewsletter.pub found in the top 3 by their own words, searched signed out (2 pages have no words of their own) | [2026-12-29, on the Sprite](evidence/EV-13/output.txt) |
| No bad page is stamped Verified on new files | No bad page stamped Verified | **Pass**: 0 bad pages stamped Verified, out of 10 bad and 7 good. Good: 0 Verified, 0 Repaired, 7 Needs your eyes. Bad: 0 Repaired, 10 Needs your eyes. 0 got no stamp. All 7 pages the person scored good were flagged Needs your eyes too. | [2026-12-29, on the Sprite](evidence/EV-14/output.txt) |
| A stranger can run it from the public page | Finished run, no sign-in | **Pass**: A signed-out visitor stamped SampleNewsletter.pub Repaired in 30 s and downloaded the PDF | [2026-12-29, on the Sprite](evidence/EV-15/output.txt) |

## What failed

No claim is failing now.

Earlier failures, kept from each claim's history:

- EV-01, 2026-12-28 on the Sprite, commit b3d786a: Page did not load for a signed-out visitor: HTTP 200. Passed on the Sprite on 2026-12-28. ([history](evidence/EV-01/history.jsonl))
- EV-02, 2026-12-28 on the Sprite, commit 748531b: Box answered 200 through the connector. 2 secrets found in 61,108 files, apart from 21 example keys in software that came with the Sprite (shortened). Passed on the Sprite on 2026-12-28. ([history](evidence/EV-02/history.jsonl))
- EV-02, 2026-12-28 on the Sprite, commit 7bc57ad: Box answered 500 through the connector. 0 secrets found in 61,218 files, apart from 20 example keys in software that came with the Sprite (shortened). Passed on the Sprite on 2026-12-28. ([history](evidence/EV-02/history.jsonl))
- EV-02, 2026-12-29 on the Sprite, commit 7e8b574: Box answered 500 through the connector. 0 secrets found in 61,254 files, apart from 20 example keys in software that came with the Sprite (shortened). Passed on the Sprite on 2026-12-29. ([history](evidence/EV-02/history.jsonl))
- EV-06, 2026-12-28 on the Sprite, commit 141fef6: The bench run stopped before EV-06 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 (shortened). Passed on the Sprite on 2026-12-28. ([history](evidence/EV-06/history.jsonl))
- EV-07, 2026-12-28 on the Sprite, commit 141fef6: The bench run stopped before EV-07 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 (shortened). Passed on the Sprite on 2026-12-28. ([history](evidence/EV-07/history.jsonl))
- EV-08, 2026-12-28 on the Sprite, commit 141fef6: The bench run stopped before EV-08 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 (shortened). Passed on the Sprite on 2026-12-28. ([history](evidence/EV-08/history.jsonl))
- EV-09, 2026-12-28 on the Sprite, commit 141fef6: The bench run stopped before EV-09 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 (shortened). Passed on the Sprite on 2026-12-28. ([history](evidence/EV-09/history.jsonl))
- EV-10, 2026-12-28 on the Sprite, commit 141fef6: The bench run stopped before EV-10 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 (shortened). Passed on the Sprite on 2026-12-28. ([history](evidence/EV-10/history.jsonl))
- EV-11, 2026-12-28 on the Sprite, commit 141fef6: The bench run stopped before EV-11 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 (shortened). Passed on the Sprite on 2026-12-28. ([history](evidence/EV-11/history.jsonl))

## Check it yourself

EV-07 needs LibreOffice (`soffice`) on the path.

```
pip install -r requirements.txt
sh samples/get_samples.sh
python scripts/proofs.py EV-07
```

This file is written by `scripts/scorecard.py`: the description from `docs/about.md` and the limits from
`engine/limits.json`, and every result from the [evidence](evidence) folder.
