# The post and the form

Drafts for Friday. Nothing here is posted or sent until Lino does it. Every number comes from a passing
Sprite run in `evidence/`: check it there before posting, and change the words if a rerun changes it.

Post it with the narrated demo video attached. Fly's page says a video earns bonus points but does not
change the score.

Where a picture suits better, use `post-before-after.png`. It shows page one of the newsletter from the run
in the video (`2559d4c4d5bb`), before and after, with that run's numbers.

## Short post, for X or Bluesky

Under 280 characters on X and 300 on Bluesky. The address is written without https:// so it fits Bluesky; both sites still make it a link. On Bluesky, tag Fly's own Bluesky account in place of @flydotio.

> Microsoft retired Publisher in October. Free converters still open old newsletters, but the words
> land on top of each other.
>
> I built AsPrinted on @flydotio. It repairs the page and checks its own work. On one, 98 words were
> missing. Now none are.
>
> http--keeper--default--lino-62.sprites.app

## Longer post, for LinkedIn or Reddit

On LinkedIn there is no @flydotio. Fly's company page is linkedin.com/company/fly-io: where the post says
@flydotio, type @Fly.io and pick the company from the list, so it shows as a link to their page.

> Microsoft retired Publisher in October. Churches and schools have years of newsletters in .pub files.
> A free converter still opens them, but on a busy page the words land on top of each other. On one
> sample newsletter, 42.7% of the words overlapped and 98 of 1,614 were missing.
>
> It turns out every Publisher file carries two answer keys: a small picture of page one, and its own
> stored text. So I built AsPrinted on @flydotio Sprites. Each file goes to a fresh computer with no
> internet. It converts the page, tries fixes, and checks each try against both keys.
>
> Plain code decides the stamp, not the AI. A file is Verified, Repaired or Needs your eyes. On that
> newsletter, no words are missing now and none overlap. Another file looked fine but had lost a whole
> table, and it was sent to a person.
>
> The original is never changed. The README is a scorecard, and every line links to its proof,
> including the runs that failed.
>
> Try it live, no sign-in: https://http--keeper--default--lino-62.sprites.app/
> Code: https://github.com/linoxbt/AsPrinted---Fly.io-Hackmas-hackathon

## Form answers

| The form asks | Answer |
|---|---|
| Name, email, Fly account email | Lino fills these in |
| What is your agent called? | AsPrinted |
| What does your agent do? | AsPrinted opens old Microsoft Publisher files and repairs the pages that break. It checks each page against the picture and the text that Publisher stored inside the file, and tells you which files it can't vouch for. |
| Which connectors? | Box, Anthropic, Pinecone |
| Link to your code | https://github.com/linoxbt/AsPrinted---Fly.io-Hackmas-hackathon (make it public first) |
| Link to your demo | https://http--keeper--default--lino-62.sprites.app/ (open it signed out first) |
| Link to your post | The post above, once it is up |
| Anything else? | Open the app and press Stamp this file. It starts a real fork, and the newsletter takes under a minute. The README is a scorecard: every line links to its proof, including what failed. |

## Before posting

1. Lino says yes to going public: the repo turns public and `QUIET` in `keeper/web.py` turns off.
2. Rerun every proof on the Sprite and check the numbers above still match.
3. Open the live link signed out, on a phone, after the keeper has been asleep.
