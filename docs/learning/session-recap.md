# Session recap: 20 to 22 December 2026

This session covered stage 7 and three of stage 8's four tasks. All data is simulated.

## Stage 7: connect n8n (complete)

- **Small API (7.1):**
  - A read-only API serves any saved report to n8n. It is open only to this computer, and it treats "not found" and "could not check" differently.
  - Adding FastAPI meant runs 21 and 22 can only be rebuilt from older commits.
- **n8n (7.2):** n8n runs in Docker on its own network, so it cannot find the databases by name. It fetched a report, showed a clear error when the API was off, and kept its login after a restart.
- **Review and decisions (7.3):**
  - A form in n8n records confirm, dismiss or request more information in a permanent table, which a secret key protects.
  - Sending the same decision twice stores it once, even when 8 identical requests arrive at the same moment.
- **Proof:** runs 104 and 105 were saved and rebuilt exactly. Run 104 holds one decision of each kind, although their notes say "Practice" rather than giving real reasons.
- **Problems:**
  - The workflow's result page first showed the wrong message.
  - A test not run against an empty database made two commits fail on GitHub until it was fixed.
  - The form still has no login of its own.

## Stage 8: evaluate and publish (part done: 8.1 earlier, and 8.2 and 8.3 this session; 8.4 not started)

- **Final test (8.2):**
  - The sealed final pair was opened once, with rules committed in advance. It met the stage 2 rule again: connections helped only where the effect was planted.
  - The gain was less than half the development gain (+0.069 against +0.154 PR-AUC), and connections without confirmed cases added almost nothing (+0.004).
- **Problem found:** the first "same claims and links" check was too strict and would have failed on any pair. It was caught before any answers were opened.
- **Sentence check (8.3):**
  - 98 of 101 summary sentences were fully supported (97%), and none added anything to the evidence.
  - The assistant marked them at the owner's choice, so the hand check the spec asks for is still open. The pass is narrow and depends on judgement.
- **Not done:** the reader test and final write-up (8.4), the stage 8 learning page, and the decision on making the repository public.

**Main takeaway:** "I fixed my rules before opening a sealed test set. The method still found the planted pattern and stayed quiet where there was none, but the gain was half what I'd seen in development and came almost entirely from links to already-confirmed cases, and I reported that as it was."
