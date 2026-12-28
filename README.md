# AsPrinted

Opens old Microsoft Publisher files and proves each one still looks and reads the way it did.

**[Try it live](https://http--keeper--default--lino-62.sprites.app/)**

## Score: 7 of 15 proven

| Claim | Target | Result | Proof |
|---|---|---|---|
| The agent runs on a Fly.io Sprite and its page is public | Page loads with no sign-in | **Pass**: Page loaded with no sign-in: HTTP 200 from http--keeper--default--lino-62.sprites.app | [2026-12-28, on the Sprite](evidence/EV-01/output.txt) |
| It reaches Box through a Sprites connector and holds no key | Connector answers, 0 secrets found on the Sprite | **Pass**: Box answered 200 through the connector. 0 secrets found in 50,153 files, apart from 21 example keys in software that came with the Sprite image | [2026-12-27, on the Sprite](evidence/EV-02/output.txt) |
| Each file opens in its own fork, which is destroyed after | 0 forks left after a run | **Pass**: 0 forks before, 1 during (bench-job-1227-202317-47a9), 0 after. Stamp: Repaired | [2026-12-27, on the Sprite](evidence/EV-03/output.txt) |
| The fork that opens files has no internet | Every outside request fails | **Pass**: 5 of 5 outside requests failed from a fresh fork | [2026-12-27, on the Sprite](evidence/EV-04/output.txt) |
| The fork that opens files can't use any connector | 0 connectors allowed | **Pass**: 0 connectors allowed on a fresh fork, while the keeper has 1 | [2026-12-27, on the Sprite](evidence/EV-05/output.txt) |
| All 21 public sample files get a stamp and a reason | 21 of 21 | **Fail**: The bench run stopped before EV-06 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 body={"error":{"code":"timeout_ms_too_large","details":{},"message":"Timeout ms too large.","request_id":null}} | [2026-12-28, on the Sprite](evidence/EV-06/output.txt) |
| The broken four-page newsletter is repaired | Stamp is Repaired | **Fail**: The bench run stopped before EV-07 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 body={"error":{"code":"timeout_ms_too_large","details":{},"message":"Timeout ms too large.","request_id":null}} | [2026-12-28, on the Sprite](evidence/EV-07/output.txt) |
| The repair loses no words | 0 of 1,614 lost | **Fail**: The bench run stopped before EV-08 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 body={"error":{"code":"timeout_ms_too_large","details":{},"message":"Timeout ms too large.","request_id":null}} | [2026-12-28, on the Sprite](evidence/EV-08/output.txt) |
| A wrong page is turned away | Match under 0.50 | **Fail**: The bench run stopped before EV-09 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 body={"error":{"code":"timeout_ms_too_large","details":{},"message":"Timeout ms too large.","request_id":null}} | [2026-12-28, on the Sprite](evidence/EV-09/output.txt) |
| A table that vanished in conversion is caught | Both files flagged | **Fail**: The bench run stopped before EV-10 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 body={"error":{"code":"timeout_ms_too_large","details":{},"message":"Timeout ms too large.","request_id":null}} | [2026-12-28, on the Sprite](evidence/EV-10/output.txt) |
| The AI can't hand out a stamp or run an unlisted repair | All bad plans refused | **Fail**: The bench run stopped before EV-11 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 body={"error":{"code":"timeout_ms_too_large","details":{},"message":"Timeout ms too large.","request_id":null}} | [2026-12-28, on the Sprite](evidence/EV-11/output.txt) |
| The PDF, editable copy and receipt land in Box, and the original is unchanged | Same fingerprint before and after | **Pass**: Original fingerprint same before and after (dd5ef2205462). Saved 3 files to AsPrinted/Rescued/SampleNewsletter (2). Stamp: Repaired | [2026-12-27, on the Sprite](evidence/EV-12/output.txt) |
| Search finds a rescued page by what it says | Right page in the top 3 | Not run yet | |
| Stamps agree with a person on files never used for tuning | No bad page stamped Verified | Not run yet | |
| A stranger can run it from the public page | Finished run, no sign-in | **Pass**: A signed-out visitor stamped SampleNewsletter.pub Repaired in 139 s and downloaded the PDF | [2026-12-28, on the Sprite](evidence/EV-15/output.txt) |

## What failed

- All 21 public sample files get a stamp and a reason: The bench run stopped before EV-06 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 body={"error":{"code":"timeout_ms_too_large","details":{},"message":"Timeout ms too large.","request_id":null}}
- The broken four-page newsletter is repaired: The bench run stopped before EV-07 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 body={"error":{"code":"timeout_ms_too_large","details":{},"message":"Timeout ms too large.","request_id":null}}
- The repair loses no words: The bench run stopped before EV-08 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 body={"error":{"code":"timeout_ms_too_large","details":{},"message":"Timeout ms too large.","request_id":null}}
- A wrong page is turned away: The bench run stopped before EV-09 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 body={"error":{"code":"timeout_ms_too_large","details":{},"message":"Timeout ms too large.","request_id":null}}
- A table that vanished in conversion is caught: The bench run stopped before EV-10 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 body={"error":{"code":"timeout_ms_too_large","details":{},"message":"Timeout ms too large.","request_id":null}}
- The AI can't hand out a stamp or run an unlisted repair: The bench run stopped before EV-11 finished: The run stopped: sprite-env sprite exec failed: sprite-env: bridge request failed status=400 body={"error":{"code":"timeout_ms_too_large","details":{},"message":"Timeout ms too large.","request_id":null}}

## Check it yourself

```
python scripts/proofs.py EV-07
```

Every line above is written by `scripts/scorecard.py` from the [evidence](evidence) folder.
