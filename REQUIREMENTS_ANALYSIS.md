# KKH-26 requirements analysis

**Assessment date** 30 December 2026 · **Department** DRDA, Kanniyakumari · **Users** District and Block officers

**Decision** The current prototype can demonstrate seven scoped routes across five government programmes. It is ready for a limited, supervised walkthrough. It cannot yet support an exhaustive search for funding or an independent compliance decision. The two previously reproduced matching failures now have regression tests. Broader discovery accuracy still needs validation.

The requirements come from the [Kanniyakumari Hackathon Problem Statement Bank v1.2, page 31](file:///Users/purushothaman/Downloads/Kanniyakumari_Hackathon_Problem_Statement_Bank_v1_2.pdf#page=31), KKH-26, source reference PS-26. The project owner additionally requested automatic collection from official websites, discovery of new programmes and expiry handling. The priorities and acceptance checks below are engineering recommendations. The brief assigns no completion percentages.

## What an officer needs to accomplish

1. **Plan a project.** Describe a public work in ordinary language. Supply the location, owner, estimated eligible cost and required baseline facts. Compare plausible schemes, explain eligibility and funding gaps, and obtain a route through implementation.
2. **Scrutinise a proposal.** Choose a scheme revision, answer only applicable questions and provide evidence references. Receive a checklist showing missing information, violations, source provisions and matters needing officer review.
3. **Trust the underlying rules.** Follow each determination back to an official document and revision. New or revised sources should enter the repository automatically. Expired or superseded rules must stay accessible for past audits without authorising new checks.

## What the repository contained at the original assessment

| Measure | Observed result | Interpretation |
|---|---:|---|
| Latest source records | 31 | 18 directory entries, 9 orders and 4 mapped routes. Entries overlap. |
| Active mapped routes | 4 | Two PM Surya Ghar components and two Namakku Naame Thittam modes. Only selected provisions are encoded. |
| Awaiting review | 25 | Includes notices, funding orders and programme summaries. Some are unrelated to project funding. |
| Expired published periods | 2 | A later extension requires separate verification. |
| Archived PDFs | 10 | 210 pages, of which 116 had embedded text, 93 used OCR and 1 was unreadable. |
| Backend tests at original assessment | 33 passed | Includes 11 tests of the fictional demo and 10 planner regression tests. No district-wide recall benchmark exists. |

Sources are the local SQLite snapshot, [collector](app/sync.py), [document archive](app/documents.py), [MNRE rules](app/guidelines.py), [Tamil Nadu rules](app/namakku.py) and [tests](tests/). The last recorded refresh reported a missing PDF for special-officer appointment order 5. This does not affect the four mapped routes. Daily checking requires a running server or an external scheduler.

## Requirement-by-requirement assessment

**Working** means demonstrated within the stated scope. **Partial** means a working subset has material gaps. The reproduction table below records the initial evaluation for comparison.

| ID | Officer requirement | Current evidence and status | Acceptance condition |
|---|---|---|---|
| P1 | Express an objective in plain language | **Working**. Local character n-gram TF-IDF and keyword matching retrieve solar, road and classroom routes. | Recognise representative paraphrases and return an explicit coverage gap when no work matches. |
| P2 | Search Union, State, mission, agency, board and special-fund sources | **Partial**. All six labels appear. TWAD is a role in a mission listing. The fund orders are leads. Collection is concentrated on TNRD and MNRE. | For each category, document an official source, its scope, the implementing body's role and a relevant tested search. Separate independent funding from implementation responsibilities. |
| P3 | Identify applicable schemes | **Partial**. Official candidates require an activity match. Incomplete candidates retain their questions without a recommendation. Pond restoration has a review lead only. | Require compatible work before recommending. Separate candidates awaiting answers from eligible routes. Test against a reference list of known applicable and excluded routes. |
| P4 | Identify possible convergence | **Partial**. Housing convergence requires housing or household toilet intent and both current source listings. Water-only searches no longer trigger it. Solar and NNT guidance describe possible funding classes. | Identify the project component, participating programmes and governing provisions. Mark unconfirmed compatibility explicitly and block duplicate costs. |
| P5 | Compare eligibility, funding, ceilings, timelines and agencies | **Partial**. Four mapped routes support comparison. Unmapped listings lack comparable rules and a checklist. | Show each route's basis, limits, required contribution, remaining allocation, timetable and responsible agency. Show unknown figures explicitly. |
| P6 | Suggest an optimised implementation strategy | **Partial**. Ranking favours known single-route contributions and relevance. No project-level allocation across compatible programmes. | Explain why a feasible route wins using verified coverage, constraints, cost gap and timing. Compare permitted combinations when supported. |
| P7 | Identify baseline surveys and give seven implementation stages | **Partial**. Concept, survey, DPR, approvals, application, funding and implementation appear for each mapped route. MNRE documents and formats use confirmation placeholders. | Each stage gives an action, responsible authority, evidence, format, applicable portal or offline route and provision. Respect actual prerequisite order. |
| C1 | Turn selected guidelines into an interactive checklist | **Partial**. Four manually encoded rule sets generate forms. PDF extraction supplies searchable text and topic labels. | A newly reviewed guideline can be mapped, validated, versioned and exercised in the interface. Changed wording must trigger review before use. |
| C2 | Request relevant details and evidence only | **Partial**. Selected planning inputs transfer to compliance. Evidence is recorded by reference. Some approval questions apply regardless of the project stage. | Show questions conditional on work, applicant, stage and funding route. Distinguish missing evidence from supplied evidence awaiting review. |
| C3 | Validate work, location, beneficiary, allowed and prohibited expenditure | **Partial**. Selected public works and owner types have checks. Special cases and other beneficiary classes remain uncovered. | Cover permitted, forbidden and out-of-scope examples. Send unencoded exceptions for review with a provision and reason. |
| C4 | Check financial limits and missing approvals or documents | **Partial**. Tested limits include remaining village grant, minimum public contribution and partner financing. | Exercise exact boundaries, overclaims, shortfalls, missing documents, exceptions and invalid inputs for every enabled route. |
| C5 | Explain violations and produce a final checklist with audit history | **Working for mapped checks**. Stored results include inputs, evidence references, reasons, revision and source fingerprint. | Reopen an earlier audit after a revision and reproduce its findings against the original document. Mark officer verification separately. |
| R1 | Keep the repository continuously updatable | **Partial**. Startup and daily refresh, duplicate suppression, source history and last-known records work. | New entries appear once. A failed fetch leaves prior records intact and exposes the error and last successful check. |
| R2 | Handle expiry, amendments and replacements automatically | **Partial**. Explicit periods and selected fiscal formats are parsed. Changed pinned PDFs suspend their mappings. A replacement at another URL may go unlinked. | Test inclusive end dates, extensions, cancellations, revised orders under new URLs and stale cached records. Keep missing links distinct from confirmed expiry. |

## Planner regression results

[Automated checks](tests/test_planning.py) and a local dashboard walkthrough confirmed the following changes.

- Pond restoration links to G.O. 175, G.2.v as a review lead while its checked source is active. It does not select a solar route or estimate funding.
- Jal Jeevan Mission returns the water listing alone. The housing and toilet case retains a conditional suggestion. A missing or expired source suppresses it.
- Solar and community hall searches keep the relevant candidates and baseline questions. A recommendation, convergence guidance for a mapped route and a seven-stage pathway require completed planning checks.
- For NNT, the planner restricts work choices to activities matching the objective. The separate compliance screen remains available for independent scrutiny.

These checks cover selected examples. They do not establish accuracy for every phrasing or project. The next priority is to measure coverage against officer-reviewed cases.

## Original planner behaviour before corrections

These were read-only observations using the original assessment snapshot, a ₹10,00,000 budget, Rural Village Panchayat, Government / Panchayat and an empty baseline. No officer audit was created. Repeat using POST /api/plan with the following request and substitute each objective.

```json
{
  "objective": "restore a village pond",
  "budget": 1000000,
  "location": "Rural Village Panchayat",
  "beneficiary": "Government / Panchayat",
  "baseline": {}
}
```

| Objective | Observed | Required outcome |
|---|---|---|
| restore a village pond | Model Solar Village was recommended with an information request and a convergence suggestion. | Suppress unrelated solar matches. Show a water-restoration lead only when supported. Otherwise disclose missing coverage. |
| Jal Jeevan Mission | Two mission leads and an unrelated PMAY-G plus SBM-G suggestion. | Keep the water lead. Suppress housing convergence without a relevant housing or household toilet objective. |
| Rural housing and toilets | Four review leads, one possible pairing and no executable checklist. | Preserve the conditional lead. Verify the applicant and both current provisions before estimating funds. |
| Build a cement concrete road | One NNT checklist, two road leads and no estimate before required answers. | With confirmed admissible inputs, show ₹3,33,334 minimum public contribution for an ordinary habitation or ₹2,00,000 for a qualifying SC/ST habitation. |
| Solarise all government buildings in my Village Panchayat | Two routes require more information. A recommendation ID is already present. | Keep both candidates. Separate zero central subsidy from conditional village assistance. Withhold final selection until sufficient answers are available. |
| Community hall | Both NNT modes appear. The partner route is selected before partner facts are supplied. | Compare public contribution with committed partner capital. Do not count partner money as a government grant. |

The checks above describe current software behaviour and test expectations. They do not establish an applicant's legal entitlement.

## Recommended work order

1. **Initial corrections completed.** In [engine.py](app/engine.py), separate text similarity from work eligibility and from route selection. Require matching project components for convergence. Add negative regression tests for the pond and water cases alongside positive solar, housing and road examples.
2. **Make coverage measurable.** Build a small DRDA-reviewed list of district objectives and expected routes across the six categories. Report missed applicable routes, irrelevant recommendations and invalid convergence suggestions separately. Do not count a board mentioned in a programme as a separate source of funding.
3. **Expand verified rule coverage.** Prioritise housing and household sanitation, drinking water, roads and water-body work. Capture the current orders, scope, exclusions, district applicability, funding basis, amendments and page references. Activate a route only after its boundary and evidence cases pass.
4. **Finish pathway and update handling.** Resolve missing forms and submission routes against original provisions. Connect successor orders, preserve historical audits and verify changed-source suspension with a replacement URL.

**Readiness decision** A supervised demo can show the solar and NNT cases now. A claim of exhaustive coverage requires a validated reference set and broader verified rules. The brief does not require a specific AI model, cloud service or government submission integration.


## Subsequent implementation

There are now seven reviewed partial routes, including PMAY-G household screening,
PMGSY-IV plains new-connectivity and approved ongoing JJM 2.0 schemes. Road and
water grant amounts remain unknown until allocations are verified.

Planning requires budget and eligibility facts, compares the remaining project
balance and exposes every ready pathway. Compliance includes financial consistency,
rule snapshots and an atomic version check before audit storage. A JSON review
workflow validates mappings against current archived PDFs. The interface exposes
source history, review controls, manual collection and download errors.

JJM and SBM-G indexes provide new PDFs for review. Transient retries, process locks
and changed-source suspension protect collection. Explicitly named revision notices
at another URL also suspend the matching mapping. This conservative pattern check
is incomplete and requires officer interpretation.

The current offline suite has 58 passing tests. Live collection and local API
checks are separate. The native browser rendered comparisons and the
missing-information workflow. Full browser interaction was limited by the
available automation controls.

P3, P5–P7, C1, C3–C5 and R1–R2 improve within this scope. Their status remains
partial. Sanitation has no standalone activated checklist. Broader official-source
coverage, convergence verification and recall measurement remain unfinished.
Existing records and audit history are preserved.
