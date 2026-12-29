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

- Page one matches the saved picture at {min_score} or better, and no area of it matches below {min_weakest_area}.
- At least {min_picture_dark_pct}% of the saved picture is ink, so a blank picture can't pass for a match.
- No words sit on top of other words for Verified, and at most {max_collision_pct_repaired}% for Repaired.
- At most {max_covered_pct}% of the words sit behind a picture.
- At most {max_lost_words_pct}% of the stored words are missing.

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
