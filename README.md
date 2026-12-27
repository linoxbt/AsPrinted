# AsPrinted

Opens old Microsoft Publisher files and proves each one still looks and reads the way it did.

## Score: 0 of 15 proven

| Claim | Target | Result | Proof |
|---|---|---|---|
| The agent runs on a Fly.io Sprite and its page is public | Page loads with no sign-in | Not run yet | |
| It reaches Box through a Sprites connector and holds no key | Connector answers, 0 secrets found on the Sprite | Not run yet | |
| Each file opens in its own fork, which is destroyed after | 0 forks left after a run | Not run yet | |
| The fork that opens files has no internet | Every outside request fails | Not run yet | |
| The fork that opens files can't use any connector | 0 connectors allowed | Not run yet | |
| All 21 public sample files get a stamp and a reason | 21 of 21 | Not run yet | |
| The broken four-page newsletter is repaired | Stamp is Repaired | Not run yet | |
| The repair loses no words | 0 of 1,614 lost | Not run yet | |
| A wrong page is turned away | Match under 0.50 | Not run yet | |
| A table that vanished in conversion is caught | Both files flagged | Not run yet | |
| The AI can't hand out a stamp or run an unlisted repair | All bad plans refused | Not run yet | |
| The PDF, editable copy and receipt land in Box, and the original is unchanged | Same fingerprint before and after | Not run yet | |
| Search finds a rescued page by what it says | Right page in the top 3 | Not run yet | |
| Stamps agree with a person on files never used for tuning | No bad page stamped Verified | Not run yet | |
| A stranger can run it from the public page | Finished run, no sign-in | Not run yet | |

## What failed

Nothing recorded as failed.

## Check it yourself

```
python scripts/proofs.py EV-07
```

Every line above is written by `scripts/scorecard.py` from the [evidence](evidence) folder.
