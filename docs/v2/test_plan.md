# Version 2 Test Plan, Ground-Truth Startups & Flow Test Specification

- **Owner:** Parth (`docs/v2/test_plan.md`, `tests/test_v2_flow.py`)
- **Authoritative Contract:** `00_PARENT.md` (and `parth.md`)
- **Last Verified Date:** `2026-12-17`
- **Compliance & Privacy Status:**
  - All five test startups below were researched exclusively via **compliant public sources** verified against `robots.txt` (`AtlasCopcoStudentPoC` User-Agent) and public website terms checks.
  - **Zero** blocked sites, LinkedIn pages, login/paywall sites, or `config/site_priority.yaml` drop-list sites are cited.
  - **Zero** personal data is recorded: `ceo` and `contact` are kept as **`to complete`** across all startups per `00_PARENT.md` §5 Rule 3.
  - **Zero** raw web page text is saved, and concise factual summaries (rather than verbatim article quotes) are used so Atlas Copco's quote-storage review (§5 Rule 5) is respected.
  - Every field without direct primary evidence stays **`to complete`** per §4.5 and §5 Rule 2.

---

## 1. Selected Test Startups (5 Companies Across Air, Gas & Vacuum)

| # | Company | Domain Focus | Official Website | Primary Technology |
|---|---|---|---|---|
| 1 | **Storelectric Ltd.** | Compressed air (grid-scale CAES) | `https://storelectric.com/` | Salt-cavern Compressed Air Energy Storage (`CAES™`) & TeesCAES (`50 MW / 30 h`) |
| 2 | **HyET Hydrogen B.V.** | Industrial gas (H₂ compression) | `https://hyethydrogen.com/` | Solid-state Electrochemical Hydrogen Compression & Purification (`EHC` / `EHP`) |
| 3 | **GRZ Technologies SA** | Industrial gas (thermochemical H₂) | `https://www.grz-technologies.com/` | Thermochemical metal-hydride hydrogen compression (`HyCo`) & solid-state H₂ storage |
| 4 | **SKYRE, Inc.** | Industrial gas (separation & compression) | `https://www.skyre-inc.com/` | Solid-state electrochemical H₂ recovery, purification & compression (`H2RENEW™` / `Gemini-1`) |
| 5 | **POLASTECH Inc.** | Vacuum technology (water-vapor vacuum sorption) | `https://polastech.co.jp/en/` | Vacuum water-vapor adsorption heat pumps & chillers using `AQSOA®` zeolite |

*(Note: All 5 startups are distinct from the 3 manual TRL validation startups in `config/v2/trl.yaml` — Carnot Compression, REJOOL GmbH, and Hydrostor — giving 8 compliant benchmark companies total.)*

---

## 2. Ground-Truth Answers Across All 41 V2 `field_id`s

Field blocks and exact `field_id`s follow `00_PARENT.md` §4.5:
- **Business & ownership (13):** `location`, `founded`, `company_type`, `ceo`, `employees`, `revenue`, `investment`, `investment_phase`, `investors`, `products_in_operation`, `looking_for`, `patent_count`, `ip_people`
- **Products, markets, finances (7):** `main_product`, `other_products`, `target_market`, `customers`, `product_cost`, `running_cost`, `production_capacity`
- **Technology (6):** `operating_principle`, `efficiency`, `materials`, `operating_conditions`, `lifetime`, `maintenance`
- **Assessment by Atlas Copco (8):** `advantages`, `competitive_advantage`, `business_model`, `business_conditions`, `competitors`, `disadvantages`, `weakness_fixable`, `maturity`
- **Value for Atlas Copco (4):** `collaboration_view`, `collaboration_point`, `threat_or_opportunity`, `ac_products_fit`
- **Links (3):** `website`, `contact`, `attachments`

> **Assessment & Value fields note:** The 12 fields under *Assessment by Atlas Copco* and *Value for Atlas Copco* are internal Atlas Copco strategic judgments reviewed/drafted at **CP3** (`assess.assess`), not objective external facts, so their ground-truth baseline before human CP3 review is **`to complete`** unless a factual element is cited solely as supporting input.

---

### Startup 1: Storelectric Ltd. (Compressed Air Energy Storage)

- **Official Website:** `https://storelectric.com/`
- **Technology Focus:** Long-duration compressed air energy storage (`CAES™`) and integrated hydrogen-CAES grid balancing.
- **Compliance check (2026-12-17):** `https://storelectric.com/robots.txt` HTTP 200 (`allowed: True`); homepage & subpages HTTP 200 with no anti-scraping terms observed.

| Block | `field_id` | Manually Verified Answer | Source URL | Evidence Date | Confidence / Uncertainty | Notes on Evidence |
|---|---|---|---|---|---|---|
| Business | `location` | United Kingdom (project site at Tees Energy Park, Teesside; company HQ city not verified on checked official pages — keep city-level HQ `to complete` unless fetched from official legal imprint) | `https://storelectric.com/teescaes/` | 2026-12-17 | Medium (UK & Teesside confirmed; registered office address not confirmed) | Teesside project & Britain grid focus confirmed on official project page. |
| Business | `founded` | `to complete` | — | — | Low (pending primary registry/official company page check) | Not verified on Storelectric's compliant primary pages checked so far. |
| Business | `company_type` | Privately held energy storage technology and project developer | `https://storelectric.com/` | 2026-12-17 | High | Homepage describes Storelectric as a technology and project developer of large-scale energy storage solutions. |
| Business | `ceo` | `to complete` | — | — | Policy lock | Personal data withheld per `00_PARENT.md` §5 Rule 3. |
| Business | `employees` | `to complete` | — | — | Missing source | Not published on checked official pages. |
| Business | `revenue` | `to complete` | — | — | Missing source | Not published on checked official pages. |
| Business | `investment` | `to complete` | — | — | Missing source | Cap and Floor portfolio selection noted on `/teescaes/`, exact capital figures not published there. |
| Business | `investment_phase` | Project development / regulatory support portfolio stage (`TeesCAES` selected for UK Ofgem LDES Window 1 Cap & Floor support) | `https://storelectric.com/teescaes/` | Dec 2026 | High | Official TeesCAES page states December 2026 Ofgem Window 1 LDES Cap & Floor selection. |
| Business | `investors` | `to complete` | — | — | Missing source | Not published on checked official pages. |
| Business | `products_in_operation` | None confirmed operational at commercial scale (`TeesCAES` is a planned 50 MW project) | `https://storelectric.com/teescaes/` | Dec 2026 | High | Official page explicitly states `TeesCAES is a planned 50MW compressed air energy storage (CAES) project`. |
| Business | `looking_for` | Grid storage project deployment / Cap & Floor support progression (`to complete` for specific partner/capital ask) | `https://storelectric.com/teescaes/` | Dec 2026 | Medium | Active project development at Tees Energy Park. |
| Business | `patent_count` | `to complete` (official site navigation references a Hydrogen Technology Patent, exact count not verified) | `https://storelectric.com/` | 2026-12-17 | Low | Navigation lists `https://storelectric.com/hydrogen-patent/`; count not yet audited. |
| Business | `ip_people` | `to complete` | — | — | Policy lock | Personal data withheld per §5 Rule 3. |
| Products | `main_product` | Long-duration Compressed Air Energy Storage (`CAES™`) — flagship planned facility `TeesCAES` (`50 MW`, up to `30 hours` continuous discharge) | `https://storelectric.com/teescaes/` | Dec 2026 | High | Verified specifications (`50MW`, `30 hours`) directly on `/teescaes/`. |
| Products | `other_products` | Hydrogen storage technology and integrated Hydrogen + CAES™ systems | `https://storelectric.com/` | 2026-12-17 | Medium | Listed in official technology navigation (`hydrogen-storage-technology/`, `hydrogen-caes-integrated-projects/`). |
| Products | `target_market` | Utility-scale / grid electricity long-duration energy storage (Great Britain electricity transmission constraints & wind curtailment) | `https://storelectric.com/` | 2026-12-17 | High | Addresses GB wind curtailment and winter wind lulls. |
| Products | `customers` | `to complete` (utility / grid counterparties unconfirmed on checked pages) | — | — | Missing source | Project is in planned/regulatory Cap & Floor phase. |
| Products | `product_cost` | `to complete` | — | — | Missing source | Not published. |
| Products | `running_cost` | `to complete` | — | — | Missing source | Not published. |
| Products | `production_capacity` | Planned single-site dispatch rating `50 MW` / up to `30 hours` (`1,500 MWh` implied energy capacity at TeesCAES; manufacturing capacity `to complete`) | `https://storelectric.com/teescaes/` | Dec 2026 | Medium | Rated project output confirmed; equipment manufacturing capacity is not applicable / unsourced. |
| Technology | `operating_principle` | Compresses air using surplus renewable electricity, stores compressed air in underground salt caverns, and expands air to generate grid power for hours or days without burning fuel | `https://storelectric.com/` | 2026-12-17 | High | Directly stated on official homepage and `/teescaes/`. |
| Technology | `efficiency` | `to complete` | — | — | Missing source | Round-trip efficiency percentage not confirmed on checked primary pages. |
| Technology | `materials` | Underground geological salt caverns (surface plant materials `to complete`) | `https://storelectric.com/` | 2026-12-17 | Medium | Subsurface storage medium explicitly identified. |
| Technology | `operating_conditions` | Continuous multi-hour/multi-day dispatch up to 30 hours at `50 MW` planned rating (`TeesCAES`) | `https://storelectric.com/teescaes/` | Dec 2026 | Medium | Pressure/temperature bounds `to complete`. |
| Technology | `lifetime` | `to complete` | — | — | Missing source | Not published on checked pages. |
| Technology | `maintenance` | `to complete` | — | — | Missing source | Not published on checked pages. |
| Assessment (8) | `advantages`, `competitive_advantage`, `business_model`, `business_conditions`, `competitors`, `disadvantages`, `weakness_fixable`, `maturity` | `to complete` (Atlas Copco CP3 internal assessment; public fact for `maturity` input: planned 50 MW project selected for Ofgem Window 1 Cap & Floor Dec 2026, not yet built) | `https://storelectric.com/teescaes/` | Dec 2026 | N/A (CP3 reviewer step) | Engine should not hallucinate Atlas Copco internal opinions without reviewer confirmation. |
| Value (4) | `collaboration_view`, `collaboration_point`, `threat_or_opportunity`, `ac_products_fit` | `to complete` (Atlas Copco CP3 reviewer assessment) | — | — | N/A (CP3 reviewer step) | Requires Atlas Copco Reviewer input (`00_PARENT.md` §8). |
| Links | `website` | `https://storelectric.com/` | `https://storelectric.com/` | 2026-12-17 | High | Verified official domain. |
| Links | `contact` | `to complete` | — | — | Policy lock | Personal/contact data withheld until Atlas Copco confirms Rule 3. |
| Links | `attachments` | Reference pages: `https://storelectric.com/teescaes/`, `https://storelectric.com/about-us/` | `https://storelectric.com/teescaes/` | Dec 2026 | High | Compliant public links. |

---

### Startup 2: HyET Hydrogen B.V. (Electrochemical Hydrogen Compression)

- **Official Website:** `https://hyethydrogen.com/`
- **Technology Focus:** Solid-state Electrochemical Hydrogen Compression (`EHC`) and Purification (`EHP`) using custom PEM membrane electrode assemblies (`MEA`).
- **Compliance check (2026-12-17):** `https://hyethydrogen.com/robots.txt` HTTP 404 (`allowed: True` per RFC 9309 / `ComplianceGate`); official technology, projects, and news pages return HTTP 200.

| Block | `field_id` | Manually Verified Answer | Source URL | Evidence Date | Confidence / Uncertainty | Notes on Evidence |
|---|---|---|---|---|---|---|
| Business | `location` | Mercatorweg 36, 6827 DC Arnhem, The Netherlands | `https://hyethydrogen.com/technology/technical-features/` | 2025-09-29 / 2026-12-17 | High | Verified company address in footer and facility relocation news. |
| Business | `founded` | `to complete` (unverified directly on checked official HyET subpages; requires primary Dutch registry / HyET history check) | — | — | Low | Intentionally kept `to complete` rather than copying third-party directory dates without direct source check. |
| Business | `company_type` | Private operating subsidiary within HyET Group (paired with HyET Solaris) | `https://hyethydrogen.com/about-us/hyet-group/` | 2026-12-17 | High | Official About page details HyET Group structure. |
| Business | `ceo` | `to complete` | — | — | Policy lock | Personal data withheld per §5 Rule 3 (do not store named individuals). |
| Business | `employees` | `to complete` | — | — | Missing source | Not published on checked official pages. |
| Business | `revenue` | `to complete` | — | — | Missing source | Not published. |
| Business | `investment` | `to complete` (EU/national grant co-funding and corporate partnerships exist, total dollar figure unverified on checked pages) | `https://hyethydrogen.com/projects-and-partnerships/` | 2026-12-17 | Low | `Funded Projects` and commercial agreements confirmed; exact equity amount `to complete`. |
| Business | `investment_phase` | Commercial scaling / series-production preparation partnership stage (e.g., Baker Hughes agreement toward series production, new Arnhem facility) | `https://hyethydrogen.com/news/` | 2025-09-29 | High | Verified on official news page. |
| Business | `investors` | `to complete` (strategic partners verified: Nippon Sanso, Baker Hughes, Pertamina NRE; equity cap table `to complete`) | `https://hyethydrogen.com/news/` | 2026-04-07 | Medium | Partnerships clearly verified; verify shareholder breakdown before claiming equity investors. |
| Business | `products_in_operation` | Small-scale H₂ compression and larger EHC/EHP purification & compression units in partner/funded programs and semiconductor recycling milestone with Nippon Sanso | `https://hyethydrogen.com/projects-and-partnerships/commercial/` | 2026-04-07 | Medium | Official commercial page and Nippon Sanso semiconductor news confirm active milestone hardware. |
| Business | `looking_for` | Series production scale-up and industrial H₂ recycling / mobility integration partners | `https://hyethydrogen.com/news/` | 2025-09-29 / 2026-04-07 | Medium | Stated in Baker Hughes series-production collaboration and Arnhem expansion news. |
| Business | `patent_count` | `to complete` | — | — | Missing source | Proprietary MEA design stated on `/technical-features/`, exact patent count not stated. |
| Business | `ip_people` | `to complete` | — | — | Policy lock | Personal data withheld per §5 Rule 3. |
| Products | `main_product` | Electrochemical Hydrogen Compressor (`EHC`) & Electrochemical Hydrogen Purifier-Compressor (`EHP`) stack systems | `https://hyethydrogen.com/technology/operating-principle/` | 2026-12-17 | High | Core product line verified across official technology pages. |
| Products | `other_products` | Custom Membrane Electrode Assemblies (`MEA`); sister company HyET Solaris makes flexible PV | `https://hyethydrogen.com/technology/technical-features/` | 2026-12-17 | High | Verified directly on technical features and group pages. |
| Products | `target_market` | Semiconductor manufacturing hydrogen recycling, natural gas grid H₂ separation, industrial heat/power, and hydrogen mobility/refueling | `https://hyethydrogen.com/news/` | 2026-04-07 | High | Covered in `/projects-and-partnerships/commercial/` and Nippon Sanso news. |
| Products | `customers` | Industrial gas & semiconductor collaboration: **Nippon Sanso**; strategic/commercial collaborators: **Baker Hughes**, **Pertamina NRE** | `https://hyethydrogen.com/news/hyet-hydrogens-technology-enables-critical-hydrogen-cost-down-in-semiconductor-manufacturing/` | 2026-04-07 | High | Named explicitly on HyET official newsroom. |
| Products | `product_cost` | `to complete` | — | — | Missing source | Not published. |
| Products | `running_cost` | `to complete` | — | — | Missing source | Claims lower energy/maintenance cost vs mechanical compressors, exact $/kg `to complete`. |
| Products | `production_capacity` | `to complete` (expanding into Mercatorweg 36 Arnhem facility for growth; annual MW/units capacity not published) | `https://hyethydrogen.com/news/` | 2025-09-29 | Low | Relocation confirmed; unit throughput capacity unstated on checked pages. |
| Technology | `operating_principle` | Applies electric current across a selective Proton Exchange Membrane (`PEM`) to transport H₂ protons and recombine purified, pressurized H₂ on the cathode with zero moving parts | `https://hyethydrogen.com/technology/operating-principle/` | 2026-12-17 | High | Detailed step-by-step on official operating principle page. |
| Technology | `efficiency` | `to complete` (exact kWh/kg or electrical efficiency metric not verified on primary checked pages — require spec sheet URL before populating) | — | — | Missing source | Described qualitatively as high-efficiency isothermal compression. |
| Technology | `materials` | Custom Proton Exchange Membrane (`PEM`) & Membrane Electrode Assemblies (`MEA`) | `https://hyethydrogen.com/technology/technical-features/` | 2026-12-17 | High | Official page confirms in-house MEA manufacture. |
| Technology | `operating_conditions` | Separates & purifies H₂ to fuel-cell grade from mixtures with nitrogen, methane, argon (exact bar/°C bounds `to complete`) | `https://hyethydrogen.com/technology/operating-principle/` | 2026-12-17 | Medium | Feed-gas tolerance documented; numeric pressure limits on checked pages `to complete`. |
| Technology | `lifetime` | `to complete` | — | — | Missing source | Not published on checked pages. |
| Technology | `maintenance` | Designed for reduced maintenance due to absence of mechanical moving parts and modular single-stack redundancy | `https://hyethydrogen.com/technology/technical-features/` | 2026-12-17 | Medium | Interval hours `to complete`; architectural basis verified. |
| Assessment (8) & Value (4) | `advantages` .. `ac_products_fit` | `to complete` (Atlas Copco CP3 internal assessment; factual non-opinion facts available only as inputs) | — | — | N/A (CP3 reviewer step) | Kept `to complete` prior to Reviewer CP3 approval. |
| Links | `website` | `https://hyethydrogen.com/` | `https://hyethydrogen.com/` | 2026-12-17 | High | Verified official domain. |
| Links | `contact` | `to complete` | — | — | Policy lock | Email/phone withheld per §5 Rule 3 (`contact` stays `to complete`). |
| Links | `attachments` | `https://hyethydrogen.com/technology/operating-principle/`, `https://hyethydrogen.com/news/hyet-hydrogens-technology-enables-critical-hydrogen-cost-down-in-semiconductor-manufacturing/` | `https://hyethydrogen.com/news/` | 2026-04-07 | High | Compliant public links. |

---

### Startup 3: GRZ Technologies SA (Thermochemical Metal-Hydride Compression)

- **Official Website:** `https://www.grz-technologies.com/`
- **Technology Focus:** Solid-state metal-hydride hydrogen storage (`DASH`) and heat-driven thermochemical hydrogen compressor (`HyCo`).
- **Compliance check (2026-12-17):** `https://grz-technologies.com/robots.txt` HTTP 200 (`allowed: True`); product & about pages HTTP 200.

| Block | `field_id` | Manually Verified Answer | Source URL | Evidence Date | Confidence / Uncertainty | Notes on Evidence |
|---|---|---|---|---|---|---|
| Business | `location` | Switzerland (EPFL research heritage; exact city/street on `/imprint/` `to complete` if not checked) | `https://www.grz-technologies.com/about/` | 2026-12-17 | Medium | EPFL origin confirmed on `/about/`; verify exact registered address from `/imprint/` if needed. |
| Business | `founded` | `to complete` (founded as an EPFL spin-off following decades of research; exact founding year not printed verbatim in checked `/about/` snippet) | `https://www.grz-technologies.com/about/` | 2026-12-17 | Low | Avoid importing unverified directory dates when official page omitted the year in text. |
| Business | `company_type` | Private EPFL spin-off cleantech company | `https://www.grz-technologies.com/about/` | 2026-12-17 | High | Stated on official About timeline. |
| Business | `ceo` | `to complete` | — | — | Policy lock | Founders named on site, but `ceo` stays `to complete` per §5 Rule 3. |
| Business | `employees` | `to complete` | — | — | Missing source | Not published on checked pages. |
| Business | `revenue` | `to complete` | — | — | Missing source | Not published. |
| Business | `investment` | `to complete` | — | — | Missing source | Investor Relations notes strategic & financial backing without exact dollar total on main page. |
| Business | `investment_phase` | Commercial product & industrial scaling phase (`delivering laboratory-scale and developing large-scale HyCo`) | `https://www.grz-technologies.com/about/` | 2026-12-17 | Medium | Timeline confirms market entry & large-scale `HyCo` development. |
| Business | `investors` | `to complete` (Investor Relations states `"Backed by Strategic & Financial Leaders"` without un-audited names in checked body text) | `https://www.grz-technologies.com/investor-relations/` | 2026-12-17 | Low | Do not list strategic investors without direct official/press confirmation URL. |
| Business | `products_in_operation` | Commercial laboratory-scale hydrogen compressor delivered; `DASH` storage, `HyCo` thermochemical compressor, `FlexiHyCo`, `DHC`, `UPSOM` portfolio offered | `https://www.grz-technologies.com/solutions/all-solutions/` | 2026-12-17 | Medium | Official product catalog and history confirm lab-scale commercial delivery & product portfolio. |
| Business | `looking_for` | Industrial & chemical process deployments, distributed power, and hydrogen refueling customers/investors | `https://www.grz-technologies.com/investor-relations/` | 2026-12-17 | Medium | Explicit segments on official solutions and IR pages. |
| Business | `patent_count` | `to complete` | — | — | Missing source | Proprietary metal-hydride alloys cited; exact count not stated on checked pages. |
| Business | `ip_people` | `to complete` | — | — | Policy lock | Personal data withheld per §5 Rule 3. |
| Products | `main_product` | `HyCo` Thermochemical Hydrogen Compressor (plus `FlexiHyCo` & `HyCo Hydrogen Refueling Station`) | `https://www.grz-technologies.com/hyco-thermochemical-hydrogen-compressor/` | 2026-12-17 | High | Dedicated official product page verified. |
| Products | `other_products` | `DASH` M/C/Power solid-state hydrogen storage series, `UPSOM` methanation reactor, `DHC` hydrogen leaks eliminator | `https://www.grz-technologies.com/solutions/all-solutions/` | 2026-12-17 | High | Listed on official All Solutions catalog. |
| Products | `target_market` | Industrial & chemical processes, distributed power & energy systems, hydrogen mobility & refueling | `https://www.grz-technologies.com/solutions/all-solutions/` | 2026-12-17 | High | Top-level solution verticals on GRZ site. |
| Products | `customers` | `to complete` (`Case Studies` link exists at `/case-studies/` — not yet audited) | `https://www.grz-technologies.com/case-studies/` | — | Missing source | Verify named case studies before populating. |
| Products | `product_cost` | `to complete` | — | — | Missing source | Not published. |
| Products | `running_cost` | Claims lower Levelized Cost of Compression (`LCOC`) by replacing electricity-intensive mechanical stages with waste heat (`exact $/kg` `to complete`) | `https://www.grz-technologies.com/hyco-thermochemical-hydrogen-compressor/` | 2026-12-17 | Medium | Value proposition stated; numeric OPEX figures missing. |
| Products | `production_capacity` | `to complete` | — | — | Missing source | Not published. |
| Technology | `operating_principle` | Reversible metal-hydride alloy absorbs hydrogen at low temperature/pressure and thermally desorbs compressed hydrogen when heated (thermal/waste-heat driven, no major moving parts) | `https://www.grz-technologies.com/hyco-thermochemical-hydrogen-compressor/` | 2026-12-17 | High | Confirmed on `/technology/` and `/hyco-thermochemical-hydrogen-compressor/`. |
| Technology | `efficiency` | Reduces electrical energy demand by utilizing thermal waste heat (`exact thermal/electrical efficiency %` `to complete`) | `https://www.grz-technologies.com/hyco-thermochemical-hydrogen-compressor/` | 2026-12-17 | Medium | Qualitative thermal recovery verified; quantitative spec sheet needed for numeric efficiency. |
| Technology | `materials` | Proprietary metal-hydride alloys storing hydrogen in a solid matrix | `https://www.grz-technologies.com/technology/` | 2026-12-17 | High | Explicitly stated on official `/technology/`. |
| Technology | `operating_conditions` | Low-pressure thermal absorption / heated desorption (`exact bar & °C` on `/hyco-thermochemical-hydrogen-compressor/` spec sheet `to complete`) | `https://www.grz-technologies.com/technology/` | 2026-12-17 | Medium | Exact operating pressure/temperature numbers not confirmed in inspected text. |
| Technology | `lifetime` | `to complete` | — | — | Missing source | Long-life performance claimed qualitatively; cycle hours `to complete`. |
| Technology | `maintenance` | Noiseless, vibrationless solid-state architecture with no major moving parts designed for low maintenance | `https://www.grz-technologies.com/hyco-thermochemical-hydrogen-compressor/` | 2026-12-17 | Medium | Architectural basis verified; maintenance interval hours `to complete`. |
| Assessment (8) & Value (4) | `advantages` .. `ac_products_fit` | `to complete` (Atlas Copco CP3 internal assessment) | — | — | N/A (CP3 reviewer step) | Awaits CP3 assessment & human review. |
| Links | `website` | `https://www.grz-technologies.com/` | `https://www.grz-technologies.com/` | 2026-12-17 | High | Verified official domain. |
| Links | `contact` | `to complete` | — | — | Policy lock | Personal/contact data withheld per §5 Rule 3. |
| Links | `attachments` | `https://www.grz-technologies.com/hyco-thermochemical-hydrogen-compressor/`, `https://www.grz-technologies.com/scientific-publications/` | `https://www.grz-technologies.com/` | 2026-12-17 | High | Compliant public links. |

---

### Startup 4: SKYRE, Inc. (Electrochemical Hydrogen Recovery & Compression)

- **Official Website:** `https://www.skyre-inc.com/`
- **Technology Focus:** Solid-state electrochemical hydrogen separation, purification, and compression (`H2RENEW™` / `Gemini-1`) plus electrolyzers & `CO2RENEW`.
- **Compliance check (2026-12-17):** `https://www.skyre-inc.com/robots.txt` HTTP 200 (`allowed: True`); `/about`, `/news`, `/hydrogen-recovery` HTTP 200.

| Block | `field_id` | Manually Verified Answer | Source URL | Evidence Date | Confidence / Uncertainty | Notes on Evidence |
|---|---|---|---|---|---|---|
| Business | `location` | 111 Roberts Street, Suite J, East Hartford, CT 06108, USA | `https://www.skyre-inc.com/about` | 2026-12-17 | High | Verified exact street address on `/about`. |
| Business | `founded` | ~2007–2008 (`18 Years in Business` newsroom post at Dec 2026; check SEC/corporate filing for exact incorporation date) | `https://www.skyre-inc.com/news` | 2026 | Medium | News headline states 18 years in business; exact incorporation year not stated directly on checked text. |
| Business | `company_type` | Private industrial/clean-technology company (conducting Regulation CF individual investor offering alongside institutional/grant heritage) | `https://www.skyre-inc.com/news` | 2026 | High | Explicitly stated in official SKYRE news headline (`opens its Regulation CF offering`). |
| Business | `ceo` | `to complete` | — | — | Policy lock | Personal data withheld per §5 Rule 3 (do not record CEO name even though published on `/about`). |
| Business | `employees` | `to complete` | — | — | Missing source | Not published on checked official pages. |
| Business | `revenue` | `$8.5 million` in newly signed production contracts (backlog/contracts metric; annual GAAP revenue `to complete`) | `https://www.skyre-inc.com/news` | 2026 | Medium | Newsroom explicitly distinguishes newly signed production contracts; annual revenue not published. |
| Business | `investment` | `to complete` (Regulation CF offering open; earlier NASA/DOE/NSF awards unquantified on checked pages) | `https://www.skyre-inc.com/news` | 2026 | Low | Check SEC Form C filings if needed; dollar capital raised not verified here. |
| Business | `investment_phase` | Commercial scaling / Regulation CF crowdfunding + contracted production backlog (reservations noted sold out through Q1 2027) | `https://www.skyre-inc.com/news` | 2026 | High | Explicitly reported in SKYRE official newsroom. |
| Business | `investors` | `to complete` (Reg CF retail investors + historical NASA/DOE/NSF research funding; equity cap table `to complete`) | `https://www.skyre-inc.com/news` | 2026 | Medium | Official pages verify Reg CF & NASA heritage. |
| Business | `products_in_operation` | Commercial `H2RENEW™` hydrogen recovery/compression line (`Gemini-1` Series) and electrolyzers / test stands | `https://www.skyre-inc.com/hydrogen-recovery` | 2026-12-17 | High | Spec sheets (`Semiconductor Spec Sheet`, `Metals Spec Sheet`) and `$8.5M` contracts support live commercial deployment. |
| Business | `looking_for` | Scaling production capacity for semiconductor/AI chipmaking, metals processing, and space exploration hydrogen infrastructure | `https://www.skyre-inc.com/news` | 2026 | High | Official newsroom explicitly cites these target verticals. |
| Business | `patent_count` | 43 issued patents (`14 U.S. patents` + `29 International patents`), plus `6 additional U.S. filings` and `22 additional international filings` | `https://www.skyre-inc.com/about` | 2026-12-17 | High | Exact itemization read directly from `/about`. |
| Business | `ip_people` | `to complete` | — | — | Policy lock | Personal inventor names withheld per §5 Rule 3. |
| Products | `main_product` | `H2RENEW™` (`Gemini-1` Series modular solid-state electrochemical hydrogen recovery, purification & compression system, `25 kg/day` modules) | `https://www.skyre-inc.com/hydrogen-recovery` | 2026-12-17 | High | Directly verified on official product page. |
| Products | `other_products` | Electrolyzers, Electrolyzer Test Stands, `CO2RENEW` electrochemical CO₂ conversion systems | `https://www.skyre-inc.com/` | 2026-12-17 | High | Official homepage links to dedicated product pages. |
| Products | `target_market` | Semiconductor / AI chipmaking manufacturing, metals heat-treating/processing, commercial space exploration, electrolyzer H₂ recapture (~10% drying-cycle recovery) | `https://www.skyre-inc.com/hydrogen-recovery` | 2026-12-17 | High | Verified across `/hydrogen-recovery` and `/news`. |
| Products | `customers` | `to complete` (named commercial customers not listed publicly in checked snippets; NASA environments noted for heritage validation) | `https://www.skyre-inc.com/news` | 2026 | Low | Preserve strict rule: do not guess unnamed commercial buyers. |
| Products | `product_cost` | `to complete` | — | — | Missing source | Pricing not published. |
| Products | `running_cost` | `to complete` (claims lower life-cycle / service costs via zero moving parts; exact $/kg `to complete`) | `https://www.skyre-inc.com/hydrogen-recovery` | 2026-12-17 | Low | Numeric OPEX unverified. |
| Products | `production_capacity` | Modular `25 kg/day` add/remove H₂ recovery increments (`factory manufacturing units/year` `to complete`) | `https://www.skyre-inc.com/hydrogen-recovery` | 2026-12-17 | Medium | Unit module capacity confirmed (`25 kg/day`); factory output capacity `to complete`. |
| Technology | `operating_principle` | Solid-state PEM electrochemical separation and compression with no moving parts (selectively pumps H₂ protons across membrane, purifying & pressurizing simultaneously) | `https://www.skyre-inc.com/hydrogen-recovery` | 2026-12-17 | High | Verified on `/hydrogen-recovery` and `/about`. |
| Technology | `efficiency` | Recovers ~10% hydrogen lost in electrolyzer gas drying cycles (`exact stack kWh/kg` `to complete`) | `https://www.skyre-inc.com/hydrogen-recovery` | 2026-12-17 | Medium | System-level recovery claim confirmed; electrical specific energy `to complete`. |
| Technology | `materials` | Catalyst-coated PEM Membrane/Electrode Assemblies (`MEA`), conductive coatings, high-pressure flow-field assemblies | `https://www.skyre-inc.com/about` | 2026-12-17 | High | Process steps explicitly listed on `/about`. |
| Technology | `operating_conditions` | Output purity up to `99.9999%` H₂ delivered at up to `31 bar` (`450 psi`) | `https://www.skyre-inc.com/hydrogen-recovery` | 2026-12-17 | High | Directly published on `Gemini-1` product page. |
| Technology | `lifetime` | `to complete` | — | — | Missing source | Not published on checked pages. |
| Technology | `maintenance` | Ultra-low maintenance claimed due to solid-state zero-moving-parts cell architecture (`exact interval` `to complete`) | `https://www.skyre-inc.com/hydrogen-recovery` | 2026-12-17 | Medium | Architecture verified; scheduled hours `to complete`. |
| Assessment (8) & Value (4) | `advantages` .. `ac_products_fit` | `to complete` (Atlas Copco CP3 internal assessment) | — | — | N/A (CP3 reviewer step) | Awaits CP3 Reviewer input. |
| Links | `website` | `https://www.skyre-inc.com/` | `https://www.skyre-inc.com/` | 2026-12-17 | High | Verified official domain. |
| Links | `contact` | `to complete` | — | — | Policy lock | Email/phone withheld per §5 Rule 3. |
| Links | `attachments` | `https://www.skyre-inc.com/hydrogen-recovery`, `https://www.skyre-inc.com/about` | `https://www.skyre-inc.com/` | 2026-12-17 | High | Compliant public links. |

---

### Startup 5: POLASTECH Inc. (Vacuum Water-Vapor Adsorption Heat Pump)

- **Official Website:** `https://polastech.co.jp/en/`
- **Technology Focus:** Water-vapor **vacuum** adsorption heat pumps (`AHP`) and industrial/data-center chillers using `AQSOA®` zeolite adsorbent.
- **Compliance check (2026-12-17):** `https://polastech.co.jp/robots.txt` HTTP 200 (`allowed: True`); `/en/` official English site HTTP 200.

| Block | `field_id` | Manually Verified Answer | Source URL | Evidence Date | Confidence / Uncertainty | Notes on Evidence |
|---|---|---|---|---|---|---|
| Business | `location` | Head Office: Nihonbashi-Kodenmacho, Chuo-ku, Tokyo 103-0001; Technology Center: Meito-ku, Nagoya-shi, Aichi 465-0092, Japan | `https://polastech.co.jp/en/` | 2026-12-17 | High | Both addresses verified in Company Profile on `/en/`. |
| Business | `founded` | Certified as a Nagoya University-affiliated venture on `September 1, 2025` (spin-out commercializing Mitsubishi Chemical `AQSOA®` / AHP; exact corporate incorporation date `to complete`) | `https://polastech.co.jp/en/` | 2025-09-01 | Medium | Official page states Nagoya University venture certification date explicitly. |
| Business | `company_type` | Private deep-tech venture / university-affiliated spin-out (`POLASTECH INC.`) | `https://polastech.co.jp/en/` | 2025-09-01 | High | Certified Nagoya University-affiliated venture commercializing inherited Mitsubishi Chemical IP. |
| Business | `ceo` | `to complete` | — | — | Policy lock | Personal data withheld per §5 Rule 3 (even where team/advisors are listed on `/en/`). |
| Business | `employees` | `to complete` | — | — | Missing source | Not published on `/en/`. |
| Business | `revenue` | `to complete` | — | — | Missing source | Not published. |
| Business | `investment` | `to complete` (Seed 2 round announced; exact JPY/USD round total not verified directly in checked `/en/` snippet) | `https://polastech.co.jp/en/` | 2026 | Medium | Headline confirms Seed 2 funding raised; exact dollar/yen figure kept `to complete` until news detail parsed. |
| Business | `investment_phase` | Seed 2 (`POLASTECH RAISES SEED 2 FUNDING`) | `https://polastech.co.jp/en/` | 2026 | High | Directly verified on `/en/` news banner. |
| Business | `investors` | `to complete` (seed-stage VC/corporate backers noted in search summary, exact investor page text on `/en/` not parsed — keep `to complete` until linked primary press page is verified) | — | — | Low | Enforce strict direct-citation check rather than memory. |
| Business | `products_in_operation` | Heritage `AQSOA®` functional adsorbent materials (`powder` & `granulated`) and earlier Mitsubishi Chemical / `InvenSor LTC10 plus` (`100 kW`, operating since 2015) reference installation at Mitsubishi Chemical Central Japan Plant; POLASTECH data-center AHP deployment underway | `https://polastech.co.jp/en/` | 2026 | High | Official `/en/` cleanly distinguishes >25 years material heritage / 2015 plant installation from POLASTECH's own new Nagoya Tech Center & Seed 2 deployment. |
| Business | `looking_for` | Data center and industrial waste-heat cooling deployments; `AQSOA®` material sampling/quotations | `https://polastech.co.jp/en/` | 2026 | High | Verified on `/en/` product & news text. |
| Business | `patent_count` | `to complete` | — | — | Missing source | `AQSOA®` IP inherited from Mitsubishi Chemical; patent count not listed on `/en/`. |
| Business | `ip_people` | `to complete` | — | — | Policy lock | Personal data withheld per §5 Rule 3. |
| Products | `main_product` | Adsorption Heat Pump (`AHP`) waste-heat driven vacuum cooling system paired with `AQSOA®` zeolite adsorbent | `https://polastech.co.jp/en/` | 2026-12-17 | High | Core product focus on `/en/`. |
| Products | `other_products` | Functional `AQSOA®` inorganic zeolitic adsorbent materials (powder and granulated forms) | `https://polastech.co.jp/en/` | 2026-12-17 | High | Offered directly for industrial inquiries on `/en/`. |
| Products | `target_market` | Data center cooling (exhaust/waste-heat utilization) and industrial sector waste-heat recovery cooling | `https://polastech.co.jp/en/` | 2026-12-17 | High | Stated explicitly on `/en/`. |
| Products | `customers` | Historical installation documented at Mitsubishi Chemical Central Japan Plant (`InvenSor LTC10 plus`, `100 kW` chilling capacity, since 2015); new POLASTECH commercial customers `to complete` | `https://polastech.co.jp/en/` | 2026-12-17 | Medium | Verified legacy plant reference; post-spinout customer names unconfirmed. |
| Products | `product_cost` | `to complete` | — | — | Missing source | Not published. |
| Products | `running_cost` | `to complete` | — | — | Missing source | Not published. |
| Products | `production_capacity` | Reference system chilling capacity example: `100 kW` (`InvenSor LTC10 plus`); POLASTECH unit/ton manufacturing capacity `to complete` | `https://polastech.co.jp/en/` | 2026-12-17 | Medium | Legacy unit capacity stated; factory throughput missing. |
| Technology | `operating_principle` | Water-vapor adsorption and desorption cycles **under vacuum** inside sealed chambers using `AQSOA®` zeolite regenerated by low-temperature waste heat | `https://polastech.co.jp/en/` | 2026-12-17 | High | Verified on `/en/` (`Adsorption behavior under vacuum`, `water vapor adsorption`). |
| Technology | `efficiency` | `to complete` (COP / thermal efficiency values on `/document/` PDFs not yet parsed) | — | — | Missing source | Technical documents page exists at `https://polastech.co.jp/document/`. |
| Technology | `materials` | `AQSOA®` (AQua SOrb zeolitic Adsorbent — inorganic zeolite developed at Mitsubishi Chemical) | `https://polastech.co.jp/en/` | 2026-12-17 | High | Directly explained on `/en/`. |
| Technology | `operating_conditions` | Regenerated by low-temperature waste heat (water vapor adsorption isotherm evaluated at `25°C` under vacuum; exact vacuum mbar & regeneration °C range `to complete`) | `https://polastech.co.jp/en/` | 2026-12-17 | Medium | Low-temperature heat & vacuum regime verified; exact mbar/°C limits in technical docs. |
| Technology | `lifetime` | >25 years material durability benchmark cited (`adsorption/desorption durability test` at Mitsubishi Chemical; full system lifetime hours `to complete`) | `https://polastech.co.jp/en/` | 2026-12-17 | Medium | Durability claims tied to heritage material tests. |
| Technology | `maintenance` | `to complete` | — | — | Missing source | Not published on `/en/`. |
| Assessment (8) & Value (4) | `advantages` .. `ac_products_fit` | `to complete` (Atlas Copco CP3 internal assessment) | — | — | N/A (CP3 reviewer step) | Awaits CP3 Reviewer evaluation. |
| Links | `website` | `https://polastech.co.jp/en/` | `https://polastech.co.jp/en/` | 2026-12-17 | High | Verified official English URL. |
| Links | `contact` | `to complete` | — | — | Policy lock | Role email `info@polastech.co.jp` exists on site, kept `to complete` per strict V2 Rule 3 until Atlas Copco confirms `contact`. |
| Links | `attachments` | `https://polastech.co.jp/en/`, `https://polastech.co.jp/document/` | `https://polastech.co.jp/en/` | 2026-12-17 | High | Compliant public links. |

---

## 3. Verification Checklists (CP1–CP4, Report, Compliance, Missing Data & Accuracy)

### 3.1 Checkpoint 1 (`AWAITING_CP1` — Plan)
- [ ] **PENDING LIVE RUN** *(Offline verified in `tests/test_v2_flow.py::test_01_four_approvals_move_job_to_done`)*: `Job.status == "AWAITING_CP1"` after `planner.plan(job)`. Live web UI run blocked by missing `DATABRICKS_TOKEN`.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01` / `tests/test_v2_planner.py`)*: `ResearchPlan.field_ids` uses only the 41 canonical `field_id`s from `00_PARENT.md` §4.5.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_04` / `atlas/v2/planner.py:29`)*: `ResearchPlan.channels` contains zero prohibited channels (`linkedin`, `blocked_domains`, `login_or_paywall`, `paid_databases`).
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01`)*: Queries stay scoped to the target startup, its website, or focus prompt without leaking personal info.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01`, `test_02a_reject_cp1_reruns_only_planner`)*: Approving CP1 transitions `Job` to `RUNNING`; rejecting CP1 reruns **only `planner.plan`** with `feedback` and increments `iterations["plan"]`.

### 3.2 Checkpoint 2 (`AWAITING_CP2` — Research & Extract)
- [ ] **PENDING LIVE RUN** *(Offline stubbed in `test_12`; live `ComplianceGate` fetches blocked by missing `DATABRICKS_TOKEN`)*: Every `Document` passed through `atlas.compliance.ComplianceGate`; zero documents come from `robots` disallowed domains, terms-forbidding domains, or LinkedIn.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01` on `MemoryBackend`)*: `Document.text` is **excluded** whenever a `Job` is serialized/saved (`00_PARENT.md` §4.2 & §5 Rule 5). Databricks Volume saved JSON check awaits `DATABRICKS_TOKEN`.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01`)*: Every `DataPoint` cites a non-empty `source_url`; `quote` respects `max 200 chars` (`00_PARENT2.md` §7).
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01`, `tests/test_v2_llm.py`)*: No external AI API was called during `extract.extract` (`llm.is_placeholder() is True`).
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_02b_reject_cp2_reruns_only_research_and_extract`)*: Rejecting CP2 reruns **only `research` + `extract`** (not `planner`), respecting `max_reruns`.

### 3.3 Checkpoint 3 (`AWAITING_CP3` — Assess & Review)
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01` and `docs/v2/trl_check.md`)*: `Assessment.trl` is either `None` (with gap explained in `trl_reason`) or an integer `1..9` justified strictly by observable evidence in `config/v2/trl.yaml`.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01`, `test_06`, `test_07`)*: `review.review` populates `DataPoint.confidence`, `DataPoint.conflict`, and `DataPoint.domain_status` (`trusted`/`new`/`blocked`).
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_06`, `test_08`)*: Contradictory claims across sources are flagged (`conflict=True`) rather than silently picked.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_02c_reject_cp3_reruns_only_assess_and_review`)*: Rejecting CP3 reruns **only `assess` + `review`** with reviewer `feedback`.

### 3.4 Checkpoint 4 (`AWAITING_APPROVAL` — Format & Export Approval)
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_09_cp4_cannot_be_disabled_by_profile_or_yaml`)*: **Mandatory gate:** `CP4` mode in `config/v2/profile.yaml` cannot be set to `off` or `auto` and cannot be bypassed in `engine.decide`.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01`)*: Final `Report.values` maps all requested fields; `ceo` and `contact` read `"to complete"`.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01`)*: Unsourced fields read `"to complete"` (zero fabricated defaults, zero LLM hallucinations).
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_02d_reject_cp4_reruns_only_report_by_default`)*: Rejecting CP4 returns job to re-formatting (`report.build`) with feedback without discarding vetted data points.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01`)*: Approving CP4 transitions job to `DONE` and enables `report.export(job, fmt)` (`pptx`, `pdf`, `docx`).

### 3.5 Final Report Checklist
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01` and `tests/test_v2_report.py` with `python-docx==1.2.0`)*: Export succeeds cleanly for `pptx`, `pdf`, and `docx`.
- [ ] **PENDING LIVE RUN**: Every non-`"to complete"` business, product, and technical claim carries a verifiable `source_url` (or `attachments` entry) in a real 5-startup output.
- [ ] **PENDING LIVE RUN**: TRL score + `trl_reason` appear with explicit evidence and missing-evidence caveats on real startups.
- [ ] **PENDING LIVE RUN** *(Offline verified in `tests/test_v2_report.py::test_versions_kept_or_started`)*: `Report.versions` logs `{version, changes, name_role, date}`.
- [ ] **BLOCKED (`DATABRICKS_TOKEN` missing)**: Stored artifacts live under `v2/reports/<job_id>/` in Databricks Volume via `atlas.storage`.

### 3.6 Source Compliance Checklist
- [ ] **PENDING LIVE RUN** *(Offline `robots.txt` check ran HTTP 200 `allowed: True` on the 5 startup domains on `2026-12-17`)*: All URLs checked with `atlas.compliance.ComplianceGate` (`AtlasCopcoStudentPoC` User-Agent + `CONTACT_EMAIL` + polite delay >= 3s) during live collection.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_12_blocked_and_refused_sites_never_enter_documents_or_points`)*: Zero LinkedIn URLs, social scraping, cache/archive workarounds, or `config/site_priority.yaml` drop-list sites in `documents` or `data_points`.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_06`, `test_12`)*: Blocked candidate sites stay marked `domain_status == "blocked"` and are never opened.

### 3.7 Missing-Data Checklist
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01`)*: Every field without a compliant source equals literal `"to complete"`.
- [ ] **PENDING LIVE RUN** *(Offline verified in `test_01`, `test_12`)*: `ceo` and `contact` always equal `"to complete"` until Atlas Copco confirms PII handling.
- [ ] **PENDING LIVE RUN**: Numeric gaps on live startups (unverified `revenue`, `employees`, `product_cost`, `running_cost`, `efficiency`, `lifetime`) are never interpolated or copied from unverified aggregators.

### 3.8 Accuracy Comparison Checklist (Weekly QA — Task 5 & Final Run — Task 6)
- [ ] **BLOCKED (`DATABRICKS_TOKEN` missing & `001184a` 25-field extractor not on `ec3800c`)**: Compare live V2 exported reports for the 5 startups in Section 2 against ground-truth answers (`right`, `wrong`, `missing_falsely`, `hallucinated`).
- [ ] **BLOCKED**: Track `field_accuracy = right / (right + wrong + hallucinated)` and `zero_hallucination_rate` across the 5 live runs.
- [x] Log observed bugs/gaps by module owner (`Nikhil`, `Ragini`, `Sachi`, `Parth`) without editing another owner's code — *Evidence: [docs/v2/test_results.md](./test_results.md) §4 (`B-01`..`B-05`) and [docs/v2/profile_notes.md](./profile_notes.md) §4.*

---

## 4. Known Unresolved Gaps & Assumptions in Test Plan

1. **Quoted text vs Rule 5 (Resolved in `00_PARENT2.md` §7):** `DataPoint.quote` (word-for-word, max 200 chars, no raw page text saved) is the active safe default; Section 2 summaries above remain concise so no unapproved page text is stored.
2. **Export dependency gap (Resolved on `ec3800c`):** `python-docx` was added to `requirements.txt` on `v2/integration` (`ec3800c`) and `python-docx==1.2.0` is installed in `.venv`.
3. **Personal email & founder visibility:** Several startup websites publish founder names and generic `info@` emails; per Rule 3, both `ceo` and `contact` are intentionally kept as `"to complete"`.

---

## 5. Task 4 Whole-Flow Test Specification & Implementation (`tests/test_v2_flow.py`)

### 5.1 Integration Status (`v2/integration` `ec3800c`)
- **Executable tests implemented in `tests/test_v2_flow.py`:** Uses the real integrated `Engine`, `JobStore(MemoryBackend())`, `Registry(MemoryBackend())`, `planner`, `extract`, `review`, `assess`, and `report`, with only research faked via realistic deterministic documents (no network calls, no Databricks storage).
- **Important finding observed on `ec3800c` during test authoring:**
  1. `atlas/v2/extract.py:50` on `ec3800c` uses `am|an|de|...` without word boundaries in `LOCATION`, which truncates `"Gothenburg, Sweden and ..."` to `"Gothenburg, Sweden an"` (already identified and fixed in Sachi's newer `upstream/main` `001184a` `extract_rules.py`, not yet merged into `v2/integration` `ec3800c`).
  2. `atlas/v2/extract.py` on `ec3800c` only extracts `location`, `founded`, `company_type`, `employees`, `patent_count`, and `website`, so TRL quotes tested with real `extract` on `ec3800c` must co-occur in a sentence matching one of those fields.

### 5.2 Implemented Fixtures & Guards (`tests/test_v2_flow.py`)
- **`no_network` autouse fixture:** Monkeypatches `socket.socket` to fail immediately on any network attempt.
- **`MemoryBackend()` for `JobStore` & `Registry`:** Zero Databricks SDK calls and zero disk persistence; checks saved JSON directly (`"text"` excluded from `documents`).
- **`make_fake_docs` + `make_engine` step wrappers:** Wraps real `planner.plan`, `extract.extract`, `assess.assess`, `review.review`, and `report.build` with call counters proving only the rejected step reruns.
- **Distinct RFC 2606 `.invalid` site families:** `www.nordicair.invalid`, `tradejournal.invalid`, `rumorblog.invalid`, `blockedsite.invalid`, `refused-source.invalid`.

### 5.3 Implemented Scenarios (`tests/test_v2_flow.py`)

| Scenario ID | Implemented Test Function(s) | Coverage & Real vs Mocked Scope |
|---|---|---|
| `T4-01` | `test_01_four_approvals_move_job_to_done` | Real `Engine`, `planner`, `extract`, `assess` (`TRL=6`), `review`, `report` (`build` + `pdf`/`pptx`/`docx` `export`); fake research only. Verifies 4 approvals, `DONE`, `"to complete"` on unsourced/personal fields, `quote <= 200`, and no `Document.text` saved. |
| `T4-02` | `test_02a_reject_cp1_reruns_only_planner` | Real `Engine` + `planner`; counters prove only `plan` reruns with feedback (`research..build` = 0). |
| `T4-03` | `test_02b_reject_cp2_reruns_only_research_and_extract` | Real `Engine` + `extract`; counters prove only `research` + `extract` rerun (`plan` = 1, `assess..build` = 0). |
| `T4-04` | `test_02c_reject_cp3_reruns_only_assess_and_review` | Real `Engine` + `assess` + `review`; counters prove only `assess` + `review` rerun and `"drop tradejournal.invalid"` removes those points. |
| `T4-05` | `test_02d_reject_cp4_reruns_only_report_by_default` | Real `Engine` + `report.build`; counters prove default CP4 rejection reruns only `report.build`. |
| `T4-06` | `test_03_rejection_limit_enforced_from_profile` | Uses shipped `load_profile()` (`max_reruns=3`); verifies empty feedback refusal and 4th rejection `EngineError` at limit. |
| `T4-07` | `test_04_cp1_edits_are_preserved` | Verifies CP1 `field_ids`, `queries`, and `channels` edits persist in `JobStore`. |
| `T4-08` | `test_05_cp2_edits_and_removals_preserved_through_done` | Verifies CP2 document/point removals stay excluded through CP3, CP4, and `DONE`. |
| `T4-09` | `test_06_cp3_rejection_blocks_site_family_and_removes_points` | Verifies `Registry` persists `"blocked"` family and real `review` drops conflicting blocked points. |
| `T4-10` | `test_07_cp3_confirmation_trusts_site_family` | Verifies `Registry` persists `"trusted"` family and real `review` promotes citation confidence to `"high"`. |
| `T4-11` | `test_08_auto_and_off_modes_behave_correctly` | Tests shipped `auto_approve.enabled: false` (`auto -> on`), `off/off/auto` advancing cleanly without conflicts, `CP3="auto"` pausing on real conflict, and `CP2="auto"` pausing on `"low"` pre-review confidence. |
| `T4-12` | `test_09_cp4_cannot_be_disabled_by_profile_or_yaml` | Verifies `CP4: off` in `Profile` and YAML still halts at `AWAITING_APPROVAL`. |
| `T4-13` | `test_10_reviewer_verification_at_cp4` | Verifies `Profile(reviewers=...)` blocks non-reviewers and accepts authorized Reviewer to `DONE`. |
| `T4-14` | `test_11_timeout_never_results_in_automatic_approval` | Verifies 48h waiting jobs trigger `engine.overdue()` (>12h) while staying at `AWAITING_CP1` / `AWAITING_APPROVAL`. |
| `T4-15` | `test_12_blocked_and_refused_sites_never_enter_documents_or_points` | Tests real `research.collect` (`stub_scout`/`stub_reader`), real `review.review_points`, and real `report.build_parts` keeping blocked/refused sites out and `ceo`/`contact` at `"to complete"`. |
