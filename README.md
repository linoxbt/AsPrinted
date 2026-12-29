# AsPrinted

Opens old Microsoft Publisher files and proves each one still looks and reads the way it did.

**[Try it live](https://http--keeper--default--lino-62.sprites.app/)**

## Score: 15 of 15 proven

| Claim | Target | Result | Proof |
|---|---|---|---|
| The agent runs on a Fly.io Sprite and its page is public | Page loads with no sign-in | **Pass**: Page loaded with no sign-in: HTTP 200 from http--keeper--default--lino-62.sprites.app | [2026-12-29, on the Sprite](evidence/EV-01/output.txt) |
| It reaches Box through a Sprites connector and holds no key | Connector answers, 0 secrets found on the Sprite | **Pass**: Box answered 200 through the connector. 0 secrets found in 61,406 files, apart from 20 example keys in software that came with the Sprite image | [2026-12-29, on the Sprite](evidence/EV-02/output.txt) |
| Each file opens in its own fork, which is destroyed after | 0 forks left after a run | **Pass**: 0 forks before, 1 during (bench-job-1229-152909-030d), 0 after. Stamp: Repaired | [2026-12-29, on the Sprite](evidence/EV-03/output.txt) |
| The fork that opens files has no internet | Every outside request fails | **Pass**: 5 of 5 outside requests failed from a fresh fork | [2026-12-29, on the Sprite](evidence/EV-04/output.txt) |
| The fork that opens files can't use any connector | 0 connectors allowed | **Pass**: 0 connectors allowed on a fresh fork, while the keeper has 3 | [2026-12-29, on the Sprite](evidence/EV-05/output.txt) |
| All 21 public sample files get a stamp and a reason | 21 of 21 | **Pass**: 21 of 21 stamped: 9 Verified, 2 Repaired, 10 Needs your eyes | [2026-12-29, on the Sprite](evidence/EV-06/output.txt) |
| The broken four-page newsletter is repaired | Stamp is Repaired | **Pass**: Repaired. Match 0.772 to 0.873, colliding words 42.7% to 0.0% | [2026-12-29, on the Sprite](evidence/EV-07/output.txt) |
| The repair loses no words | 0 of 1,614 lost | **Pass**: Lost words 98 to 0 of 1,614 | [2026-12-29, on the Sprite](evidence/EV-08/output.txt) |
| A wrong page is turned away | Match under 0.50 | **Pass**: Highest wrong-page match 0.142 | [2026-12-29, on the Sprite](evidence/EV-09/output.txt) |
| A table that vanished in conversion is caught | Both files flagged | **Pass**: Sample98.pub: 16 words missing, Needs your eyes; Sample2000.pub: 16 words missing, Needs your eyes | [2026-12-29, on the Sprite](evidence/EV-10/output.txt) |
| The AI can't hand out a stamp or run an unlisted repair | All bad plans refused | **Pass**: 8 of 8 bad plans refused | [2026-12-29, on the Sprite](evidence/EV-11/output.txt) |
| The PDF, editable copy and receipt land in Box, and the original is unchanged | Same fingerprint before and after | **Pass**: Original fingerprint same before and after (dd5ef2205462). Saved 3 files to AsPrinted/Rescued/SampleNewsletter (10). Stamp: Repaired | [2026-12-29, on the Sprite](evidence/EV-12/output.txt) |
| Search finds a rescued page by what it says | Right page in the top 3 | **Pass**: 2 of 2 pages of SampleNewsletter.pub found in the top 3 by their own words, searched signed out (2 pages have no words of their own) | [2026-12-29, on the Sprite](evidence/EV-13/output.txt) |
| No bad page is stamped Verified on new files | No bad page stamped Verified | **Pass**: 0 bad pages stamped Verified, out of 10 bad and 7 good. Good: 0 Verified, 0 Repaired, 7 Needs your eyes. Bad: 0 Repaired, 10 Needs your eyes. 0 got no stamp. All 7 pages the person scored good were flagged Needs your eyes too. | [2026-12-29, on the Sprite](evidence/EV-14/output.txt) |
| A stranger can run it from the public page | Finished run, no sign-in | **Pass**: A signed-out visitor stamped SampleNewsletter.pub Repaired in 24 s and downloaded the PDF | [2026-12-29, on the Sprite](evidence/EV-15/output.txt) |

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

Every line above is written by `scripts/scorecard.py` from the [evidence](evidence) folder.
