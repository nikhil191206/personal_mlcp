# Final UI: Market & Technology Scout

The Market & Technology Scout, styled after atlascopcogroup.com (dark teal header and hero, cream sections, sand accent,
Source Sans, the Atlas Copco Group logo). Five simple pages: Dashboard, Facts, Sources, Companies, Report.

This folder is **not part of the git repository**. Do not push it.

## Run

```powershell
cd "c:\Users\Ragini Pawar\OneDrive\문서\Atlas_ML_CP\Final_UI"
npm install        # first time only
npm run dev
```

Open http://127.0.0.1:5180. `npm run dev` also starts the team's Python API from `..\personal_mlcp` on port 8790
(it only reads that folder; nothing in it is changed). Stop both with Ctrl+C.

## Notes
- Pick a run in the header. The run with the most items opens first.
- Saving a fact or confirming a source starts a new pipeline run, as in the team's apps. The status bar shows progress.
- Colours, fonts and logo come from atlascopcogroup.com: teal `#054e5a` / `#04424d`, sand `#e1b77e`, cream `#fcf8f2`.
