# Version 2 – status and demo script (28 Dec 2026)

## What is done
- Sachi's extraction and review work and Parth's TRL rules, profile file and flow tests are merged on branch `v2/ragini-nikhil-next`.
- The profile file now controls the search limit, document limit, pages per site and the trade-feed switch (Parth's open gaps closed).
- Full test run: 1010 passed, 2 skipped. Final_UI production build works.
- Live run on the five test startups (public pages only, compliance gate, 3 s delay): all five went through CP1 to CP4 to DONE. Table: `docs/v2/live_run_results.md`. Tool: `python -m tools.v2_live_run "Name=https://site/" ...`.

## Honest limits to say in the meeting
- Fields filled are 2 to 8 of 41 per startup: only the company's own pages were read. The stored-items, SEC and news sources gave no pages, so the numbers are low.
- TRL stays "to complete" for all five: the rules need evidence (and 2 independent sources for L7–9) and none was found. We did not weaken the rules.
- REJOOL and Hydrostor give no TRL for the same reason. Sachi and Parth should review this.
- CEO and contact stay "to complete" by rule. LLM provider is still a placeholder.

## Demo steps (about 5 minutes)
1. Start the app, open Version 2, create a job for one company (for example SKYRE with its website).
2. CP1: show the plan, approve. CP2: show sources and the blocked-site notices, approve.
3. CP3: show data points with links, conflicts and low-confidence items kept visible, approve.
4. CP4: show the final one-page report with logo, approve. Show that reject needs feedback.
5. Download the PDF, PPTX and DOCX. Open the Companies page: search and A–Z.
6. Open `docs/v2/live_run_results.md` to show the five-startup results.

## Next
- Add more source types (news, SEC) so more fields fill.
- Team review of TRL rules for REJOOL and Hydrostor.
- Add the real LLM provider once the mentors confirm it.
