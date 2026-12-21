# Extraction results

Owner: Sachi. Rules are in `atlas/v2/extract_rules.py`, the engine step is `atlas/v2/extract.py`.

## What has and has not been run

The real run on the five startups from `test_plan.md` (Storelectric, HyET Hydrogen, GRZ Technologies, SKYRE,
POLASTECH) has not been done yet. The workspace where the rules were written cannot open those websites, so no real
page text was available. The table below comes from five invented startups (`tests/fixtures/pages/`, every text starts
with a "SAMPLE TEXT" line). I wrote those texts, so the table shows that the rules work and that the guards hold. It does
not show how many fields a real site gives. The 15 of 41 target on real sites is still open.

To run it on a real startup, on a machine that has the repo and the `.env` values:

```
python -m tools.v2_extract_run "Storelectric" --website https://storelectric.com/ --website-only --save-fixtures
python -m tools.v2_extract_run "Storelectric" --website https://storelectric.com/        # full research step, needs Databricks
```

The script reads pages only through the page reader and the Compliance Gate. `--save-fixtures` writes a trimmed text
file per page into `tests/fixtures/pages/` (first line `URL: ...`, no personal data). Then add the startup to
`startups.json`, write the values you checked by hand in `expected.json`, and run:

```
python -m tools.v2_extraction_table
python -m pytest tests/test_v2_extract_pages.py -q
```

The tests then run on the real pages too. A value found by the rules that is not in `expected.json` counts as wrong.

## Table on the sample startups

| Startup | Pages | Data points | Fields filled (of 41) | Wrong values found by hand |
|---|---|---|---|---|
| Kelvora Compression B.V. | 2 | 27 | 22 | none |
| Brinecell Energy Ltd | 2 | 14 | 12 | none |
| Vaporsorb Systems K.K. | 1 | 17 | 16 | none |
| Hydrion Separations Inc. | 2 | 19 | 18 | none |
| Metahyd GmbH | 1 | 13 | 13 | none |

Three of the five have 15 or more fields filled. The sample texts were written to contain facts, and they also
contain traps: a sector figure ("the hydrogen sector in Europe employs 5000 people"), a rival's head count and founding
year on a news page, a list of countries after "based in", pending patents, and a planned production capacity. None of
the traps is extracted (`test_traps_are_never_extracted`).

## What the rules do

Every value is a piece of the sentence as written, so the quote always proves it. A number is kept only with its unit or
currency. A range stays a range ("90 to 95%", "-20 to 60 °C", "€2 to 3 million", "11-50"). A rule fires only on an explicit
phrase, never on a guess. At most three points per field are taken from one page.

| Block | Fields with rules |
|---|---|
| Company | location, founded, company_type, employees (website is set by the engine step) |
| Money | investment, investment_phase, investors, revenue, looking_for |
| Product | main_product, other_products, target_market, customers, products_in_operation, production_capacity |
| IP | patent_count, ip_people (a role such as "in-house patent attorney", never a name) |
| Technology | operating_principle, efficiency, materials, operating_conditions, lifetime, maintenance |
| Cost | product_cost, running_cost |

Decisions worth knowing:

- Pending patent applications are not counted in `patent_count`.
- A planned or expected production capacity is skipped. It is a plan, not a fact.
- Founding needs a founding word. "Launched in 2023" and "since 2012, we ..." are not taken.
- On the company's own site, a sentence about the whole sector is not taken for the company's head count, funding or
  founding year. Product and technology sentences are not filtered this way.
- `ip_people` answers the template question (employees with an IP background) only when a page names such a role. A
  page saying the technology is licensed from a university is not taken as an answer.
- The real personal-data check (the Version 1 scrubber) also removes some company names that look like person names. In
  the sample texts it dropped "Customers include Lindgren Gases, Portside Hydrogen and Nordic Steelworks" and
  "Hydrion Separations, based in Cambridge, Massachusetts". Real customer lists will lose some sentences the same way.
  It is the safe direction, and the Version 1 scrubber is not ours to change.

## Location fix

The two bad values from the Hyperloop TT and Aeristech runs came from two faults in the old rule:

- "UK, Germany an": the list of small words inside a place name ("am", "an", "upon") had no word boundary, so it matched
  the start of "and" and stopped there.
- "Warwickshire" alone: a county or region was accepted as a place.

The new rule reads the place phrase up to its end, keeps the full "City, Region, Country" as written (including "the
Netherlands" and "Frankfurt am Main"), and rejects a lone county, a continent, and a list of several countries (those are
offices or markets, not a head office). If one page gives both "Espoo" and "Espoo, Finland", the fuller one is kept.
Tests: `tests/test_v2_extract_rules.py` (location cases) and `test_the_location_bug_cases_are_fixed_on_the_pages`.
The original sentences from those two runs were not available, so the tests use sentences built to hit the same faults.
Please add the real Aeristech and Hyperloop TT sentences once they are saved as fixtures.

Another fault found on the way: an employee count written "1,200" was turned into "1200", and the citation guard then
rejected it because "1200" is not in the quote. Values are now kept as written, and review compares them after
normalising.

## Review rules (`review.py`)

- Own website or a trusted site: high. A new site: medium. No source address: low.
- Two or more independent sites with the same value raise the level by one (medium to high).
- Two different values for a field with one true value (location, founded, employees, patent_count, website): conflict,
  all kept. "Espoo" and "Espoo, Finland" agree. Fields that can hold several values (investors, products, operating
  limits, funding rounds over time) never conflict. With the larger number of points this stops false conflicts such as
  "700 bar" against "40 to 70 °C".
- Nothing is dropped any more. A blocked site keeps `domain_status` blocked, a rejected citation stays rejected, and a
  site named in feedback ("drop example.org") is marked rejected. All of them get confidence low and are ignored by the
  report and the TRL. The Word brief has a "Points not used" section with the reason for each.

## TRL check on Parth's three manual examples

Scored with the claims of each example used as quotes, with the rules as they are in `config/v2/trl.yaml` today (it does
not yet have `negative_keywords`, `min_sources` or `needs_independent_source`, so the defaults apply: one site for levels 1
to 6, two sites with one independent for 7 to 9).

| Example | Manual TRL | Rules give | Why |
|---|---|---|---|
| Carnot Compression | 6 | 6 | match |
| REJOOL GmbH | 7 | none | all evidence is from rejool.de, and level 7 needs an independent source |
| Hydrostor | 9 | none | the wording hits no keyword of any level |

The rules never rate above the manual value, which is the safe direction. Two things are for Parth: decide whether an own
site alone can reach level 7 (switching the independent source off is not enough, because REJOOL has all its evidence on one
site, and relaxing both the independent source and the two-site minimum gives it level 8, one level too high), and add
keywords for operating-facility wording ("commercially contracted", "delivering ... on the grid").
The test `test_rules_never_rate_above_the_manual_example_and_carnot_matches` keeps this from getting worse. The two
tests that wait for the new YAML keys cannot be unskipped until Parth pushes them.

## Report check

PDF, PPTX and DOCX were made from a run with many filled fields (Kelvora), one with three fields, one with none, and a
stress case (every field with three 150-character values, a 54-character company name), and opened as images.

- PDF and PPTX stay on one page in every case. Long values are cut with "…" and the full value is in the Word brief.
- Fixed: on the PPTX a long company name wrapped onto a second line and ran under the first block. The title size now
  shrinks for names over 44 characters (never below 14 pt).
- "to complete" shows for every missing value, the TRL scale and version table are in place, and the Atlas Copco Group logo
  shows. The company logo and product picture boxes show their placeholder text until files are given.
- Fields that can hold several values show up to three, separated by semicolons.
