# How it works: Version 1 and Version 2

Two pictures from our presentation (slides 12 and 14). Use them with the demo.

## Version 1 (what we built first)

![Version 1 process flow](../images/version1_process_flow.png)

Choose filters and approve sources, start a run, read only allowed pages, pull out facts, remove repeats, filter, group stories, check, then people mark each fact correct or wrong. Results go to the web app and to the PDF and PowerPoint reports. The whole run finishes first; nobody is waited for.

## Version 2 (what we are building on top of it)

![Version 2 process flow](../images/version2_process_flow.png)

In the picture, dashed shapes are parts of Version 1 that we improve. Dotted lines are new parts. The flow:

1. **Enter the startup name** (and an optional focus). A batch of names is allowed; repeats are skipped.
2. **Validate the input**, then the job is created and queued.
3. **Planner agent** writes the research plan.
4. **CP1:** a person approves or rejects the plan. A reject needs written feedback.
5. **Research agents** read only allowed public pages (never LinkedIn, paid or login sites; 3 seconds between pages). Raw pages and files are kept.
6. **CP2:** a person approves the data and the sources.
7. **AC assessment and TRL agent** gives the Atlas Copco view and a Technology Readiness Level (1 to 9). A level needs real evidence; levels 7 to 9 need two independent sources.
8. **Reviewer and source policy agent** checks access, marks each fact confirmed or not confirmed with a confidence level, and flags conflicts. Trusted and blocked sites are saved in the source registry.
9. **CP3:** a person checks the facts and sources. The job waits here.
10. **Formatting agent** fills the Atlas Copco one-page template (six blocks, TRL scale, version table). The draft is saved and the reviewer is told.
11. **CP4:** the final approval is always a person. Nothing is ever approved automatically.
12. **Report builder** makes the PPTX and PDF (and a Word brief) with the company logo. The final report is stored in Databricks and shown in the web app.

## Where this is in the code

- Engine and checkpoints: `atlas/v2/engine.py`, `atlas/v2/models.py`
- Reading and rules: `atlas/v2/reader.py`, `atlas/v2/research.py`, `atlas/v2/review.py`
- TRL: `atlas/v2/assess.py`, `config/v2/trl.yaml`
- Report: `atlas/v2/report.py`
- Test run on five startups: `docs/v2/live_run_results.md`
- Status and limits: `docs/v2/handover.md`
