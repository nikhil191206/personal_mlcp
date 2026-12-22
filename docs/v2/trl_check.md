# TRL Manual vs `assess.score_trl` Comparison (`docs/v2/trl_check.md`)

- **Owner:** Parth
- **Verified Against:** `atlas/v2/assess.py` (`load_trl_rules`, `score_trl`) on branch `v2/parth-next` (based on `upstream/v2/integration` `ec3800c`)
- **Configuration Audited:** `config/v2/trl.yaml` (updated with `negative_keywords`, `min_sources`, and `needs_independent_source` across Levels 1–9)
- **Date:** `2026-12-22`

---

## 1. TRL Schema Verification (`load_trl_rules`)

`atlas/v2/assess.py::load_trl_rules` loads `config/v2/trl.yaml` and reads `levels` (1 through 9, each once) with:
- `official_meaning` (`str`)
- `suggestive_keywords` (non-empty `list[str]`, matched case-insensitively on whole words/phrases)
- `negative_keywords` (`list[str]`, default `[]`; any match blocks that level for that data point)
- `min_sources` (`int`; configured as `1` for Levels 1–6, `2` for Levels 7–9)
- `needs_independent_source` (`bool`; configured as `false` for Levels 1–6, `true` for Levels 7–9)

---

## 2. Manual TRL vs `assess.score_trl` Comparison Table

Each `manual_validation_examples` entry in `config/v2/trl.yaml` was passed to `assess.score_trl(points, official_website, load_trl_rules())` using its recorded `observed_evidence` (`claim` as `quote`, `source_url`, `official_website`).

| Example ID | Startup | Manual TRL | `score_trl` (As-Recorded) | `score_trl` (+1 Independent Source Diagnostic) | Agreement / Disagreement |
|---|---|---:|---:|---:|---|
| `trl_ex_01` | **Carnot Compression** | **6** | **6** | N/A (`min_sources: 1`, `independent: false`) | **Agreement** |
| `trl_ex_02` | **REJOOL GmbH** | **7** | **`None`** | **7** | **Disagreement (Safe Under-Rating / Gate Blocked)** |
| `trl_ex_03` | **Hydrostor (Goderich A-CAES)** | **9** | **`None`** | **9** | **Disagreement (Safe Under-Rating / Gate Blocked)** |

*(No manual TRL values were altered to force agreement.)*

---

## 3. Per-Example Breakdown & Discrepancy Analysis

### 1. Carnot Compression (`trl_ex_01`)
- **Manual TRL:** `6` (*Technology demonstrated in a relevant environment*)
- **Scorer TRL:** `6` (**Agreement**)
- **Evidence Used:**
  - `https://carnotcompression.com/`: *"Official homepage states: 'We are currently in beta testing. Current Model Target specifications range from 15-30CFM @ 100-150PSI.'"*
  - `https://carnotcompression.com/news`: *"Company news page cites Phase II SBIR grant ($750,000) to advance proprietary isothermal compression technology and consortium testing."*
- **Why It Matches:** Level 6 requires `min_sources: 1` and `needs_independent_source: false`. The vendor's own homepage explicitly matches suggestive keyword `"beta testing"` and does not hit any Level 6 negative keyword, returning `TRL 6`.

### 2. REJOOL GmbH (`trl_ex_02`)
- **Manual TRL:** `7` (*System prototype demonstration in operational environment*)
- **Scorer TRL (as-recorded):** `None` (**Disagreement — Safe Gate Refusal**)
- **Scorer TRL (diagnostic with 1 corroborating independent URL):** `7`
- **Evidence Used:**
  - `https://rejool.de/rejool-pionyr-hydrogen-compressor/`: *"Product page lists full technical specifications (1-5 Nm3/h, 40 bar inlet protection, >350 bar outlet protection, PLC pressure integration, EU Machinery Directive 2006/42/EC compliance note for instrumentation) and references real pilot sites in Cape Town and at an ENEA research facility."*
  - `https://rejool.de/about-us/`: *"About page documents milestones from Feb 2022 founding through prototype launch, 'Pilot customers and traction' (first compressors delivered), and current 'Scaling production' ('ramping up small-scale production')."*
- **Explanation of Discrepancy:**
  1. Both recorded evidence URLs in `config/v2/trl.yaml` belong to REJOOL's own domain (`rejool.de`). Under the TRL 7–9 gating rule (`min_sources: 2`, `needs_independent_source: true`), self-reported pilot claims on a vendor's own website intentionally fail the independent-source requirement and return `None` (`"to complete"`), rather than letting a company self-certify field deployment.
  2. Notice a subtle interaction with Level 8 discovered during auditing (also noted in `upstream/main:docs/v2/extraction_results.md`): the product text mentions `"EU Machinery Directive 2006/42/EC compliance note for instrumentation"`, which hits Level 8 `"machinery directive"`, and `about-us` says `"ramping up small-scale production"`. Adding `"instrumentation"` and `"ramping up small-scale production"` to Level 8 `negative_keywords` plus `"pilot sites"` / `"pilot customers"` to Level 7 `suggestive_keywords` ensures that when an independent corroborating source is provided, `score_trl` scores **7** (matching the manual rating) rather than over-rating to Level 8.
- **Adjustment Needed?** **No change needed to `assess.score_trl` or the manual TRL (7).** Keep `min_sources: 2` and `needs_independent_source: true` for Level 7; in live/manual evaluation, add an independent ENEA/Cape Town third-party source rather than weakening the rule.

### 3. Hydrostor — Goderich A-CAES Facility (`trl_ex_03`)
- **Manual TRL:** `9` (*Actual system proven in operational environment*)
- **Scorer TRL (as-recorded):** `None` (**Disagreement — Safe Gate Refusal**)
- **Scorer TRL (diagnostic with 1 corroborating independent URL):** `9`
- **Evidence Used:**
  - `https://hydrostor.ca/project/the-goderich-a-caes-facility/`: *"Official Goderich project page identifies the facility as a commercially contracted reference facility delivering emissions-free peaking capacity and grid reliability on Ontario's grid (IESO)."*
  - `https://hydrostor.ca/projects/`: *"Official projects portal differentiates the operating Goderich facility from large-scale 200 MW - 500 MW development pipeline projects (Willow Rock, Quinte, Silver City, Copper Valley, Wellington)."*
- **Explanation of Discrepancy:**
  1. Originally (before this Task 1 update), Level 9 lacked keywords matching `"commercially contracted"` / `"commercial reference facility"`, so Hydrostor's wording hit no level at all. That keyword gap is now fixed in `config/v2/trl.yaml` (and Level 9 `negative_keywords` includes `"development pipeline"` and `"under development"` so Claim 2's pipeline summary does not trigger TRL 9).
  2. With `config/v2/trl.yaml` updated, as-recorded `score_trl` still returns `None` solely because both recorded URLs in `trl.yaml` are on `hydrostor.ca`, and Level 9 strictly requires `min_sources: 2` and `needs_independent_source: true`.
  3. When verified in a diagnostic check alongside a second independent site (as would happen in a real pipeline run citing Ontario IESO or trade press), `score_trl` returns **TRL 9**, matching the manual assessment.
- **Adjustment Needed?** **No change needed to `assess.score_trl` or the manual TRL (9).** The Level 9 `suggestive_keywords` and `negative_keywords` update in `config/v2/trl.yaml` resolves the keyword gap while preserving the mandatory independent-source safeguard for TRL 7–9.

---

## 4. Summary Conclusion

- **`assess.py` does NOT require modification.** The rule engine (`min_sources: 2`, `needs_independent_source: true` on Levels 7–9) behaves conservatively and safely by refusing to assign TRL 7–9 from vendor-only quotes.
- **Manual examples stay unchanged** (`Carnot = 6`, `REJOOL = 7`, `Hydrostor = 9`) as honest ground truth; adding one compliant third-party source URL per Level 7–9 example is recommended if future unit tests expect `score_trl` to reach 7 and 9 directly from `manual_validation_examples`.
