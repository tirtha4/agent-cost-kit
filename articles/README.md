# Files for the articles

Each folder goes with one article on X by [@tirthaexe](https://x.com/tirthaexe). The Python needs 3.10 or newer and uses only the standard library. Nothing here makes a network call, spends credits or sends a message.

| Folder | Article | Start with |
|---|---|---|
| [`prospecting/`](prospecting) | How to tell if an AI agent is actually saving you money | [`Prospect-Costs.xlsx`](prospecting/Prospect-Costs.xlsx) |
| [`returns/`](returns) | How to teach a support bot when to ask a follow-up question | [`returns.py`](returns/returns.py) |
| [`alerts/`](alerts) | How to keep your AI agent running when a platform cuts you off | [`alerts.py`](alerts/alerts.py) |

## prospecting

Open `Prospect-Costs.xlsx`. The Compare sheet puts a full review next to the AI shortlist. Replace the minutes, fees and value per match in rows 19 to 25 with your own.

- Change D19 from 2 to 3 minutes. The shortlist goes from $37 to $53.
- Change C25 from $5 to $1. The full review goes from a $2 gain to a $10 loss.
- In Listings, each company has a note with the role and its link.

`python check_counts.py` recounts the 50 decisions from `evidence.json`. Edits to the workbook don't change that file.

**About the sample:** 50 Greenhouse listings, one per employer, collected on 29 December 2026. It's a convenience sample. The same AI assistant did both passes, and no recruiter checked its calls. Listings change and disappear, so open the page again before you act on one.

## returns

`python returns.py` runs 25 test cases against Best Buy's US holiday return policy, as read on 29 December 2026. Try the three questions from the article inside this folder:

```python
from datetime import date
from returns import base, decide

print(decide(base, date(2027, 1, 10)))
print(decide(base, date(2027, 1, 20)))
print(decide(base))
```

It only answers questions about dates. It can't approve a return, and it isn't connected to Best Buy. Read the current policy before you reuse the rules.

## alerts

- `python alerts.py` plays the chat outage, then runs 11 tests. The delivery provider is fake and the database is temporary.
- `python check_offers.py` checks the ten saved prices in `offers.json`, from a Google Shopping search on 29 December 2026.

The watcher expects an offer that's already been verified. A production version also needs real account linking, delivery status from the provider and safe handling of more than one worker.
