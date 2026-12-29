# Decisions

One entry per choice that would surprise someone. Newest first.

## 2026-12-28: One page per part, after the layout of Framer's Index template

Lino turned down the first two page designs. The layout now follows Framer's free Index template
(indexx.framer.ai): a framed column on a fine grid, a two-tone headline, a picker in the middle of the top
section, rows of cells split by thin lines, and a large app window. Only the layout was studied, from
screenshots of the live preview. No code was copied, and Framer has no way to export it. Index's invented
logos, customer quote and purple colour were left out because AGENTS.md section 7 rules them out.

Each part has its own page: `/` (the newest real run), `/check`, `/how`, `/stamps`, `/runs` and `/proof`.
The stamps page reads `engine/limits.json` each time it loads. The proof page reads the same
`claims()` function that writes the README, so the two can't disagree.

The mark is a printer's registration target, drawn in Figma on a 64 unit grid, with two gold quarters.
Printers use the target to check that plates line up, and AsPrinted checks that a file lines up with its
own saved picture. The dot picture on `/how` (`keeper/static/answer-key.png`) is the real picture saved
inside `SampleNewsletter.pub`, from the Apache POI samples, enlarged as dots.

## 2026-12-27: Forks have no spend limit, so the public page has a daily cap

During a run, `fly sprites spend-limit bench-job-...` showed no limit, while the template has $3 and the
keeper $5. A fork does not carry its template's limit, and the keeper's grants can't set one. Two things
bound the cost instead: each job has a 5-minute deadline and its fork is always destroyed, and the page
starts at most 120 runs in any 24 hours, about four hours of fork time. The page shows how many are left.

The page offers only the public samples, never uploads. It leaves out `60685.pub`, which looks like a real
person's CV, and `SampleBrochure.pub`, whose second page shows a painting still in copyright.

The page's two typefaces are served from the keeper, with their licences next to them, so a visitor's
browser makes no call to a font service.

## 2026-12-27: Box is a free personal account, reached only by the keeper

Box's sign-up first offered a paid plan at about 72 USD. The free Individual plan (10 GB, 250 MB per file)
is enough, and the connector works with it. Lino connected it in the Fly dashboard. Its access rule allows
only Sprites whose names start with `keeper`, so no `bench-job-` fork matches it.

`keeper/box.py` calls the gateway with plain HTTP and no key. Rescues go to a new folder under
`AsPrinted/Rescued` each time, and an upload never replaces a file, so a rerun can't overwrite anything.

The key search for EV-02 found 21 matches on the keeper, all in language runtimes and tools that come with
Fly's Sprite image: Go and Erlang test keys, npm's docs, SDK type files. EV-02 lists every match by file
and kind, never the text. It passes only if nothing is found outside those two install folders:
`/usr/local/share/mise/installs/` and `/opt/s2-default/`. Our code, `/home/sprite`, `/etc`, `/tmp` and
every process's environment had none.

## 2026-12-27: The bench is a service on each fork, and the keeper only moves bytes

The template runs `bench/start.sh` as a service named `bench` on port 8080. Checkpoint v2 holds it, so
every fork starts it on its own. The keeper reaches a fork at `http://bench--<fork>.sprite.internal`
through one more grant:

```
fly sprites services register bench-template bench --port 8080 -- /home/sprite/asprinted/bench/start.sh
fly sprites grants create keeper-calls-bench --service bench --source-label keeper --target-label bench
fly sprites checkpoint create -s bench-template --comment "bench service on 8080 ..."
```

`engine/run.py` was split into `look()` and `repair()` so the bench can answer `/look` before the
repairs start. `rescue()` still calls both. On five sample files, the old and new code gave the same
receipts, timing aside.

A destroyed fork stays in the list as "deleting" for a few seconds and still counts toward the Free plan's
3 Sprites. A second fork made in that window was refused with HTTP 402. `forks.destroy()` now waits until
the fork is gone.

EV-05 was first recorded before any connector existed, so the keeper had 0 too. It is rerun after Box is
connected.

## 2026-12-27: Route A works. The keeper forks and destroys benches with grants, and holds no token

Step 1 passed on route A at 20:08 UTC. From inside the keeper, a fork of `bench-template` stamped
`SampleNewsletter.pub` Repaired (match 0.873, 0.0% colliding, 0 of 1,614 words lost, 117 seconds), could
not reach the internet, and was destroyed. No Fly token is on any Sprite.

Fly's docs list `sprite.fork` as a grantable service but don't show the call from inside a Sprite, and
`sprite-env sprite` has no fork command. `sprite-env` talks to a local bridge at `/.sprite/api.sock`. We
pointed `SPRITE_ENV_SOCKET` at a listener to see its requests: every action is
`POST /v1/sprites/<name>/control/<action>`. Fork follows the same shape with the body of the public fork
API. This path is not documented, so if a Fly update breaks it, fall back to route B.

Grants, run from the coding agent's machine:

```
fly sprites grants create keeper-forks-bench  --service sprite.fork    --source-label keeper --target-label bench
fly sprites grants create keeper-clears-bench --service sprite.destroy --source-label keeper --target-label bench
fly sprites grants create keeper-runs-bench   --service sprite.exec    --source-label keeper --target-label bench
```

From inside the keeper:

```
curl -sS --unix-socket /.sprite/api.sock -X POST http://sprite.internal/v1/sprites/bench-template/control/fork \
  -H "Content-Type: application/json" -d '{"id":"v1","new_sprite_name":"bench-job-001"}'
sprite-env sprite exec bench-job-001 --timeout-ms 400000 -- /bin/sh -lc 'cd /home/sprite/asprinted && .venv/bin/python -m engine.run samples/publisher/SampleNewsletter.pub /tmp/out --tries 24'
sprite-env sprite destroy bench-job-001
```

The fork reply is a stream of JSON lines and was HTTP 200. The destroy reply says `deleting`, and the fork
was gone from `fly sprites list` 15 seconds later. `sprite.exec` was granted only to run step 1 before the
bench service exists. Step 2 decides whether the keeper still needs it.

Still unknown: whether a fork carries the template's spend limit. Until that is checked, the keeper puts
a time limit on every job.

## 2026-12-27: The bench is Ubuntu 24.04 with LibreOffice 24.2.7.2, plus DejaVu and OpenSymbol

The default Sprite image is Ubuntu 26.04, whose LibreOffice is not the version the limits were set on.
The template is built from `ubuntu:24.04`, which ships LibreOffice 24.2.7.2, the version in the spec:

```
fly sprites create bench-template --label bench --image ubuntu:24.04 --skip-console
fly sprites spend-limit set bench-template 3
apt-get install -y --no-install-recommends libreoffice-draw poppler-utils fonts-liberation \
  fonts-liberation-sans-narrow fontconfig python3-venv python3-pip git ca-certificates curl \
  fonts-dejavu-core fonts-opensymbol
```

With only the Liberation fonts, the plain conversion of the newsletter lost 1,067 of 1,614 words, against
106 in the spec. LibreOffice falls back to DejaVu and OpenSymbol for characters other fonts lack, and
`--no-install-recommends` had left both out. With them, the plain conversion loses 98 words, which is
close to the spec. The repaired result was the same both times.

Other things that cost time:

- Sprites 2 had to be switched on in the organization's settings. Sprites made before that stay on
  Sprites 1, which has no spend limits.
- The Free plan allows 3 Sprites in all, running or not. Lino deleted the unused `web-terminal` Sprite so
  the keeper, the template and one fork fit.
- `fly sprites file push` refuses `/tmp` as a target. Push into `/home/sprite/asprinted` instead.
- Commands on the bench run as root, and the image has no `sudo` and no systemd.
- `fly sprites network-policy set` sets the deny rule over HTTPS. No SSH to `sprites.dev` is needed, which
  matters because the coding agent's machine can't reach port 22.

## 2026-12-27: Four checks instead of one score

A single picture score rated a newsletter with 123 colliding words (0.857) about the same as a clean
brochure (0.853). The stamp now needs the picture match, colliding words, covered words and lost words to
pass together.

## 2026-12-27: Split linked stories before touching fonts

LibreOffice puts the whole story into every linked text box. Splitting it back took colliding words from
49.9% to 0% on the four-page sample. Font changes alone left 123 on page one.

## 2026-12-28: The desk, the proof page, and holding back the trick

- The public site still runs only the public samples, as the spec says. Files of your own go to the desk, a second
  Sprite service named `desk` on the keeper (port 8081, `keeper/desk.sh`). Its exposure is `authenticated`, so a
  signed-out visitor is sent to the Sprites sign-in page. The desk adds uploads and the Box inbox. Its runs are marked
  `upload` or `box` in the queue and the public address answers 404 for them.
- Both addresses share one SQLite queue. Only the public service runs the worker, so there is still one fork at a time.
  The worker looks for new runs every 3 seconds, because the desk adds them from its own process.
- An upload is kept as sealed bytes until the bench takes it, and deleted when the run ends.
- The proof page now shows every record: command, exit code, machine, time, commit, attachments, full output and every
  earlier try, failures included. The stamps page was removed; its limits table moved to the proof page.
- Lino chose to keep the saved picture and saved words out of public view until the entry is submitted. `QUIET` in
  `keeper/web.py` does that on the public address only. Held-back lines on the proof page are counted, not dropped
  silently. Set it to False on 1 January.
- The Box connector's token ran out at 21:47 UTC on 27 December. On 28 December the gateway answered
  `oauth_unreachable` for several minutes, then worked again without a reconnect. The Box page now says when this happens and links to the
  connector in the Fly dashboard.

## 2026-12-28: Blind scoring for EV-14, and engine proofs on a bench

- `engine/limits.json` is frozen as of today, before any new file was scored.
- The bench has a third step, `POST /plain`: LibreOffice's conversion and nothing else, no checks and no stamp.
  It was copied onto `bench-template` and saved as checkpoint v3:

  ```
  fly sprites file push -s bench-template -p bench/app.py /home/sprite/asprinted/bench/app.py
  fly sprites exec -s bench-template -- sprite-env services restart bench
  fly sprites checkpoint create -s bench-template --comment "bench service with /plain for blind scoring"
  ```

- The desk's Score new files page asks for plain pages of each file in `AsPrinted/New files`. They are made through
  the run queue, one fresh bench per file, so they never need a second fork while a visitor's run is going. The page
  shows only those pages and each file's own note, and saves good or bad. The scores lock before the engine stamps
  the first of these files.
- EV-06 to EV-11 open .pub files, so on the Sprite they run on a bench: `scripts/on_bench.py` puts the proof in the
  same queue, the worker forks a bench and runs `scripts/proofs.py` there, and `record.py` on the keeper records it.

## 2026-12-28: The Inbox is rescued every night

- `keeper/nightly.py` lists `AsPrinted/Inbox` and rescues each file not rescued before. A file is remembered by its
  Box id and sha1 in the `rescued` table of `runs.db`, which `tidy()` never trims. A new version of a file has a new
  sha1, so it runs again. A run that fails is not remembered, so it is tried the next night.
- Files go through the run queue one at a time, so a visitor's run waits at most one file.
- Fly's notes say services and loops don't keep a Sprite awake and that scheduled work should use an automation.
  This one runs at 02:17 UTC, holds the Sprite awake while files run, stops starting files after 50 minutes, and is
  stopped after an hour:

  ```
  sprite-env automation create nightly-inbox --cron "17 2 * * *" --exec --timeout 3600 --after sleep_if_woken --paused \
    -- /bin/sh -lc "cd /home/sprite/asprinted && /home/sprite/venv/bin/python -m keeper.nightly >> /home/sprite/data/nightly.log 2>&1"
  sprite-env automation run nightly-inbox
  sprite-env automation resume nightly-inbox
  ```

- Tested by hand on the keeper before the schedule was turned on. The first run rescued `SampleNewsletter.pub`
  (Repaired, saved to `AsPrinted/Rescued/SampleNewsletter (5)`). The second run found 1 file, rescued before, and
  started nothing.

## 2026-12-28: The repair stops at the first passing try

- `engine/run.py` now stops trying fonts and widths as soon as a try gets Repaired from `engine/stamp.py`. Before, it
  ran every try and kept the best. The stamp rules and `engine/limits.json` did not change.
- It was copied onto `bench-template` and saved as checkpoint v4, and `keeper/forks.py` forks from v4:

  ```
  fly sprites file push -s bench-template -p engine/run.py /home/sprite/asprinted/engine/run.py
  fly sprites exec -s bench-template -- sprite-env services restart bench
  fly sprites checkpoint create -s bench-template --comment "bench with the repair loop that stops at the first passing try"
  ```

- Every proof that runs the repair was recorded again on the Sprite after this: EV-01, EV-03, EV-06 to EV-12 and EV-15.

## 2026-12-28: Model suggestions, called only when the built-in search fails

- The keeper calls Claude (`claude-opus-5-6`) through Fly's Anthropic connector, which only Sprites named `keeper...`
  may use. No key is on any Sprite. Forks are named `bench-job-...`, so they cannot reach it.
- It is asked only when the built-in search ended in Needs your eyes and the file uses fonts that are not installed.
  It sees the picture saved inside the file and the plain page, never the `.pub` file. Its answer is limited by a
  schema to the missing font names, the bench's installed fonts and widths from 60 to 130 in steps of 5. The bench
  checks every plan again with `valid_plan()` and runs one more round. `engine/stamp.py` decides the stamp.
- Its plans are kept per file fingerprint in `~/data/plans`, so a sample run again does not call it again.
- The bench allows that one second round and no more, and only with plans. Saved as checkpoint v5:

  ```
  fly sprites file push -s bench-template -p bench/app.py /home/sprite/asprinted/bench/app.py
  fly sprites file push -s bench-template -p engine/run.py /home/sprite/asprinted/engine/run.py
  fly sprites exec -s bench-template -- sprite-env services restart bench
  fly sprites checkpoint create -s bench-template --comment "bench allows one second round with plans after Needs your eyes"
  ```

- First test on the keeper, on the file kept off the page that the built-in search leaves at a match of 0.69: the
  model gave 4 plans, which scored 0.687, 0.687, 0.584 and 0.481. None beat the built-in search, so the stamp stayed
  Needs your eyes. The call used 2,204 input and 658 output tokens. On the newsletter the built-in search passes, so
  the model is never called there and the result is the same as without it.

## 2026-12-28: The AWS key pattern in EV-02 matches whole words only

- EV-02 failed once on commit 748531b: "2 secrets found". Both were `PIL/ImageFont.py` and its compiled copy in
  the keeper's Python. Pillow 13.0.0 came in with the Anthropic SDK and keeps a font in that file as base64 text,
  and part of that text reads `AKIA` and 16 capitals. That is data inside a font, not a key.
- The pattern now needs the key ID to stand alone, with no base64 letters just before or after it. A real key ID
  in a config file, an environment variable or quotes still matches; this was tested both ways. The failed run is
  kept in `evidence/EV-02/history.jsonl`.
- Lino chose to keep the model step after that result. It costs about 2 cents per stuck file, runs only after the
  built-in search fails, and cannot change a stamp by itself. The step 5 gate holds: EV-11 passes on the Sprite, and
  on the newsletter the result is the same with and without the model.

## 2026-12-28: Search over the rescued sample pages

- Lino made a free Pinecone Starter account and connected it to the keeper. Like the other connectors it only
  works for Sprites named `keeper...`. No key is on any Sprite.
- One document index, `asprinted-pages`, on AWS `us-east-1` (the only region Starter allows), with `body` as a
  full-text field. The connector can make an index but not delete one, so the name stays fixed.
- The bench reads each rescued page's words with `pdftotext` and hands them over as `rescued-text.json`, so the
  keeper never parses anything made from a file. Saved as checkpoint v6:

  ```
  fly sprites file push -s bench-template -p bench/app.py /home/sprite/asprinted/bench/app.py
  fly sprites exec -s bench-template -- sprite-env services restart bench
  fly sprites checkpoint create -s bench-template --comment "bench gives the rescued text of each page for search"
  ```

- After a sample run the keeper adds one document per page. A page's id comes from the file's fingerprint, so the
  same sample run again replaces its pages. A person's own files and Box files are never added.
- First test on the keeper: adding 2 pages took 1 second and a search found them right away. The very first add,
  seconds after the index was made, got a 502 from the gateway, so an add now waits 15 seconds and tries once more.
- EV-13 searches, signed out on the public page, five longer words that appear on only one page of the newsletter,
  and needs that page in the top 3. Pages whose longer words all appear on other pages are not searched, and the
  proof says how many.

## 2026-12-29: Fonts that worked are remembered

- When a run ends Repaired, the keeper saves the stand-in for each missing font in `~/data/fonts.json`. Only a
  Repaired run counts, because its fonts passed every check in `engine/stamp.py`.
- The next file that misses any of those fonts sends them to the bench as one extra plan. The bench checks it
  with `valid_plan()` like any other plan, and the engine still tries its own first guess before it.
- Tested on the keeper: the newsletter rescued twice. The first run saved 8 stand-ins; the second sent them as a
  plan and was Repaired at the same 0.873.

## 2026-12-29: Box reads are asked again after a 500

- EV-02 failed twice, each time on the first Box call of a proof batch: Box answered 500 through the connector,
  and a few minutes later EV-12 used Box without trouble. Four calls in a row a little later all got 200.
- The nightly Inbox rescue makes the same kind of first call, so this was fixed in the client, not in the proof.
  `keeper/box.py` asks again up to twice, after 2 and 6 seconds, when a read gets a 5xx. Uploads are never sent
  again, so nothing is saved twice. Both failed runs are kept in `evidence/EV-02/history.jsonl`.
