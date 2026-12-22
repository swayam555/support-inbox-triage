# Support inbox triage for Kelvin Home Appliances

The client asked for AI to answer every support email automatically. This is what I'd put in front of their team first: a review queue that drafts a reply only when their ticket data fully answers the question, and gives everything else to a person with the facts and a next step. **It never sends anything.**

![The review queue in use](docs/demo.gif)

[Recording as MP4](docs/demo.mp4) · [Note to the client](CLIENT_NOTE.md) · [Results for all 24 messages](out/results.json)

## Run it

Python 3.10 or newer. Nothing to install, no API key, no network.

```
python3 run.py
```

It prints one line per message and writes `out/queue.html`, the page the team would use. Open that file in a browser. The output is also committed, so you can look without running it.

Tests: `python3 -m unittest`

## What it does with the 24 messages

| Lane | Messages | Which |
|---|---|---|
| Reply ready to check | 9 | m05, m09, m10, m12 and m22 (one reply), m14, m17, m19, m24 |
| Needs a person | 13 | m01, m07 and m15 (one case), m02, m03, m04, m08, m11, m13, m18, m20, m21, m23 |
| Not customer support | 2 | m06 supplier invoice, m16 sales pitch |

## What the data said that the request didn't

- **Most emails can't be answered from the export.** It has no orders or refunds (m02, m18), and one ticket isn't in it (m21).
- **The export is a 7 am snapshot.** It can't tell a customer where today's technician is (SR-40112).
- **It can be wrong.** SR-39877 is closed, but the customer says the machine is still leaking.
- **The emails have no sender address.** Anyone who guesses a ticket number could get someone's visit time, which alone rules out automatic sending for now.
- **One email contains an Aadhaar number** (m08), so "send it all to the model" isn't safe.
- **SR-4011 is one digit short** and resembles both SR-40112 and SR-40118. The tool asks for the full number and doesn't guess.
- The client calls it "last Thursday's inbox", but 11 December 2026 is a Friday. SR-40118 is booked for a Sunday, which is worth confirming.

## How it decides

`triage.py` holds all the logic. A draft needs all of these: one ticket number, a wording it recognises as a plain status question, no sign of risk, and a record that answers it. Anything unfamiliar goes to a person, so an unknown message costs the team time but doesn't send a customer a wrong answer.

Dates and slots are copied from the ticket record, and `check_draft` stops the run if a draft contains any other date, time or number. ID and phone numbers are masked in all output.

I chose fixed rules over a model for this version because the decisions are easy to check and no customer data leaves the machine. The cost is narrow coverage: the accepted wordings were written with this one day of email in view, so **expect fewer drafts on a new day's inbox**.

The tests cover what I'd least want to get wrong: risky emails never get a draft, dates match the record, and personal numbers don't leak.

## How it was built

Codex CLI wrote the code from three prompts, kept in [`docs/codex`](docs/codex):

1. [Build](docs/codex/01-build.md): the scope and rules, set after reading the data.
2. [Review](docs/codex/02-review.md): fixes after reading the code and opening the page. The main one was an Aadhaar number written with hyphens getting past the masking.
3. [Probes](docs/codex/03-probes.md): fixes after trying messages that aren't in the sample. Some customers were being filed as "not support", and Hinglish reports of smoke weren't marked urgent.

The page was also tested in Chrome: approve, edit, mark wrong, reload and download.

## What I'd change

I'd replace the wording rules with a model that only labels what the customer is asking, and keep the code in charge of facts, risk checks and replies. I'd do that once the team has labelled about two weeks of real email, so there is something to measure it against.

## Running it on 1,800 emails a week

**What it needs:** a mailbox connection, live read access to tickets and refunds, sender checks, a shared database in place of browser storage, logins, and an alert for urgent cases. My rough guess is three to four weeks for one engineer, depending mostly on access to the client's systems.

**Model cost, if one is added:** I assume 2,000 input and 500 output tokens per email, or 3.6M in and 0.9M out a week. At list prices checked on 23 December 2026:

| Model | Price per million tokens (in / out) | Per week | Per month |
|---|---|---|---|
| Claude Haiku 5.5 | $0.10 / $0.50 | about $0.81 | about $3.50 |
| Claude Sonnet 5.6 | $2 / $10 | about $16 | about $70 |

Hosting would be extra. Staff review time is the larger cost: at an assumed one minute per email, 1,800 emails is 30 hours a week.

## How the team reviews, corrects and trusts it

- **Review:** each reply sits beside the customer's email and the ticket record it came from.
- **Correct:** staff edit the reply, or mark it wrong and say why. This works for misfiled emails too. Decisions are saved in that browser and download as a CSV.
- **Trust:** compare those decisions weekly for each type of question. I'd consider automatic sending only for plain visit-date replies, after at least 200 reviewed with no wrong facts, and with live data and sender checks in place. Safety, legal, conduct, refund and ID cases stay with people.

## Where I stopped

This is a first version for one day of email. It doesn't connect to a mailbox, read attachments or share decisions between staff.
