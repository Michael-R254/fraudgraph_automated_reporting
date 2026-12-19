# Stage 5: locking the evidence

## What we built

A fixed record of why each claim was put on the review list, called an evidence pack, and a permanent log of every run. Months later, we can rebuild an old flag and show whether it comes out the same.

## How it works

1. **Build** (`evidence/pack.py`). Collects the claim's facts, its place on the list, the main reasons for its score, the four signals and any gaps. Every fact gets an ID, such as `R1`.
2. **Lock.** Turns the pack into text and calculates its fingerprint. The same facts make nothing new. A changed fact makes version 2, and version 1 stays.
3. **Save** (`audit/store.py`). Stores the run and its packs in Postgres, all or nothing.
4. **Rebuild.** Checks the code, data and answers are the ones the run used, makes the pack again and compares it. The result is "same", "different" or "could not check".

## Words to know

| Word | Meaning here |
| --- | --- |
| Hash, or fingerprint | A short code worked out from some text. Change one character and the code changes |
| Run | One time we ranked the claims and made the packs |
| Trigger | A rule the database runs by itself. Ours refuses edits and deletions |
| Transaction | A group of changes that all happen, or none do |
| Commit | One saved version of the code in Git |

## Choices we made

| Choice | Why | Cost |
| --- | --- | --- |
| Three reasons up and one down | Most listed claims have no signal flagged, so the score needs its own reasons | Smaller reasons are left out |
| Keep dates and code versions out of the pack | Otherwise every run would make a new version | They must be looked up in the run's record |
| Save runs with unsaved code changes, but mark them | Work is not held up | Those runs can never be rebuilt |
| Save packs as plain text | Postgres's own format can reorder it, which would break the fingerprint | Harder to search inside |

## Limits

- A fingerprint shows that a pack changed. It does not stop the change.
- Our database account is an administrator, so someone with its password could switch the trigger off. A real system would use an account with fewer rights.
- To rebuild a flag made by older code, you must first switch to that commit.
- The reasons explain the model's sums. They do not explain why fraud happens.

## Likely interview questions

**What is a hash, and why use one?**
It is a short code worked out from the pack's text. If someone changes a figure later, the code no longer matches, so we know not to trust the pack. It is like a tamper-evident seal: it shows the jar was opened, but does not stop anyone opening it.

**Why do human decisions sit outside the pack?**
The pack holds what was known when the claim was flagged. A decision comes later. Writing it into the pack would change the evidence the person was judging.

**How do you prove an old flag can be reproduced?**
I read the run's settings, check the code, data and answers have not changed, rank again and compare the new pack with the saved one, character by character. If anything has changed, the system says "could not check" instead of guessing.
