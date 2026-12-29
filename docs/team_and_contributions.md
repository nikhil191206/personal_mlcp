# Team and contributions (Group 8, VIT Pune)

Project: Market & Technology Insight System for Atlas Copco (Version 1 delivered, Version 2 in progress).
Guide: Prof. Kalyani Ghuge. Mentors: Ankit Mishra, Gaurav Tiwari, Amisha Batra.

| Member | Roll no. | Main area |
|---|---|---|
| Ragini Pawar | 12411012 | Website, Version 2 engine, API, sources, reports with logos, tool evaluation |
| Sachi Dhoka | 12414274 | Fact extraction, review and assess rules, report builders, brain |
| Nikhil Shah | 12414976 | Pipeline, storage, blocked-site pipeline, repo and Databricks owner |
| Parth Sardeshmukh | 12414313 | Testing, documentation, TRL rules, profile config, flow tests |

## Version 2 contributions

**Ragini**
- Version 2 engine: job store, four checkpoints, batch start, source registry, research and page reader, API routes, Startups pages.
- Companies page (search, A to Z), company logos and wordmarks in the website and in the PDF, PowerPoint and Word reports.
- Merged Sachi's and Parth's work and fixed the flow tests to follow the new review rule.
- Wired the profile file (search limit, document limit, pages per site, trade feeds).
- Live run on five real startups (`tools/v2_live_run.py`, `docs/v2/live_run_results.md`).
- Made pages faster (read handlers run side by side, short caches).
- Company profile sheet: bigger text, name wordmark when no logo.
- Web scraping tool evaluation for Atlas Copco: 6 tools, 3 tests, scores and a recommendation.
- Handover, demo script, "how it works" page with the Version 1 and Version 2 flow pictures.

**Sachi**
- Field list for the Atlas Copco template (41 fields).
- Extraction rules for 25 fields and the cut-off location fix.
- Review rules (nothing is dropped, conflicts only for one-value fields), assess step, draft wording.
- Report builders (PPTX, PDF, DOCX) and report checks.

**Nikhil**
- Version 1 pipeline, storage on Databricks, blocked-site pipeline, labelling tools.
- Owner of the main repository and the Databricks workspace.
- Version 2 parts shared with Ragini (notices, parallel page reader, tests, cleanup tool). To confirm with Nikhil.

**Parth**
- TRL rules (`config/v2/trl.yaml`: negative keywords, minimum sources, independent source rule).
- Grouped profile file and its notes.
- 15 full-flow tests, test plan with five startups, test results, offline compliance audit and handover.
- Version 1: frontend (`app/`), documentation and QA.

## Open items by owner

| Item | Owner |
|---|---|
| Review REJOOL and Hydrostor (no TRL without an independent source) | Sachi, Parth |
| More sources (news, SEC, stored items) so more fields fill | Ragini, Sachi |
| Real AI provider | Nikhil, Sachi |
| Atlas Copco's exact template file | Ragini (ask mentors) |
| Notifications, hosting, login | Nikhil, Ragini |
| Wider test on 30 or more startups | Parth, Ragini |
