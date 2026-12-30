# GovScheme DSS — KKH-26
Local prototype for **Government Schemes Planning & Decision Support System**, DRDA Kanniyakumari, based on the official problem bank v1.2, page 31. Scope is limited to the required two components and shared scheme repository.

## Start locally (macOS / Linux)
Requires Python 3.11+ (tested on Python 3.12). No LLM account, PostgreSQL, Node.js build or API key needed.

```bash
cd govscheme-dss
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. API documentation: http://127.0.0.1:8000/docs.

On Windows PowerShell use `python -m venv .venv` and ` .\.venv\Scripts\Activate.ps1` (without the leading space). SQLite is created on first start at `data/dss.sqlite3`. To start with a separate DB, set the `DSS_DB` environment variable.


## Government source updates

The default server refreshes SQLite at startup and every 24 hours while running. There is no network call on the planning or compliance request path. Restarting the server triggers a fresh check. For a separate database set DSS_AUTO_SYNC=1 explicitly. Use one server worker. A standalone refresh for a local scheduler is available with `.venv/bin/python -m app.sync`.

The collector reads the [state directory](https://tnrd.tn.gov.in/rdweb_newsite/project/reports/Public/StateSchemes.php), [central directory](https://tnrd.tn.gov.in/rdweb_newsite/project/reports/Public/CentralSchemes.php), their linked scheme summaries, the [recent order register](https://tnrd.tn.gov.in/latest_gos.php) and the two MNRE PDFs in app/sync.py. The collector also follows recent order PDFs and monitors [Tamil Nadu G.O. 175](https://tnrd.tn.gov.in/project/go_files/3_10_2026_175_en.pdf) independently of the rolling register. The order feed contains notices, including financial releases. An order is not necessarily a new scheme.

Open Scheme repository to see source links, checks and dates. GET /api/sources returns the latest refresh report and items. GET /api/sources/{key}/history returns revisions. An unchanged refresh updates the check time. A failed fetch retains the last known record. A missing directory entry does not prove cancellation.

The system uses Indian dates, inclusive of the last day. It recognizes explicit implementation periods written as “implementation from DD.MM.YYYY to DD.MM.YYYY” and the phased fiscal period format used by AGAMT. The MNRE window ends on 31 March 2027. Both state routes under G.O. 175 use 5 November 2026 through 31 March 2031 (annexure B.ii and C). Unknown periods remain under review. Expiry describes the referenced period only. Check extensions and district availability before committing funds.

## Using the engines

Try “Solarise government buildings in my Village Panchayat”. The government building component provides zero central assistance. Model Solar Village estimates are conditional on selection, ownership and the remaining village grant. The checklist covers public projects in Tamil Nadu. Collective applications need separate review. The seven stages are planning aids. Confirm actual procedures, formats and approvals with the authority.

New directory entries become searchable leads automatically. Only checked rule mappings are used for decisions. The app verifies the PDF fingerprint and checks page anchors for MNRE. G.O. 175 is a scan. Its two mappings in app/namakku.py were checked visually against the annexure and depend on the exact file digest. A changed PDF suspends that mapping. Review the new provisions, dates, digest and page anchors in app/sync.py and app/guidelines.py before enabling a revision. New orders at different URLs require review for applicability. Scanned documents and arbitrary legal text are not automatically converted to enforceable rules.

The original six fictional examples are retained separately. To run the original demo use a fresh DSS_DB path with DSS_AUTO_SYNC=0. Evidence references need officer verification. This local app lacks authentication. Keep it on localhost.

## State programme walkthrough

Choose Project planning and describe a cement concrete road costing ₹10,00,000. Choose Rural Village Panchayat and Government / Panchayat. Identify schemes, select the proposed work and confirm public use and admissible donor sources. Recalculate after selecting the official habitation classification.

- Public participation uses one third for ordinary habitations or one fifth for designated SC/ST habitations. Whole-rupee minimums round upward. The example requires ₹3,33,334 or ₹2,00,000 respectively. The displayed grant is an upper estimate assuming the minimum contribution, eligible expenditure and no other funding. District availability and sanction still matter.
- Open Check for the selected route. The planner transfers declarations and the primary work. Enter the actual public contribution, requested grant, other proposed components and supporting references. Overclaims, missing evidence and inadmissible components are checked separately.
- Try a community hall to compare the two routes. Partners in Development requires an assigned village, partner financing, DRDA oversight, a project agreement and a three- or five-year maintenance term. Partner capital is separate from government subsidy.
- The NNT checklists cover selected public assets only. Tank works, exclusive CSR water restoration, special execution exceptions and other unlisted proposals need separate scrutiny. Confirm all amendments before sanction. The seven stages are a reference outline. The initial request goes to the Collector before feasibility review.

## Guideline archive

Scheme repository → View guidelines → Inspect PDF text opens searchable pages. For recent government orders expand the listing itself. Use Download saved PDF to compare a reference against the original. SQLite stores one local copy per SHA-256. The endpoints are GET /api/documents/{digest}/pages?q=phrase and GET /api/documents/{digest}/pdf.

The updater extracts embedded text and can run Apple Vision locally via the Swift command line on macOS. Only the first 30 pages needing recognition per document are attempted. OCR is configured for English and can misread amounts, tables, Tamil or symbols. Page topic tags are search aids. Unreadable pages require visual review. The original collector limited each file to 12 MB and 150 pages. The current limits and index batching are documented below. It retains up to 30,000 characters per page. The first pass may take longer. Inspect the latest refresh errors in /api/sources. A listed order can have a missing PDF. On the initial archive run the special-officer appointment order numbered 5 returned HTTP 404.

## Tests

    .venv/bin/python -m pip install -r requirements-dev.txt
    .venv/bin/python -m unittest discover -s tests -v
    node --check app/static/app.js

## Cross-source planning

Planner search covers the full collected descriptions, mapped components and state grant-fund notices. Categories can overlap. TWAD is a board involved in the water mission and the state renewable energy agency implements Model Solar Village. These roles alone confer no extra funding. Grant orders remain review leads. The solar mobilisation option cites section 6.6. The [housing and sanitation example](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2288998&lang=1&reg=3) is a review lead while both listings are available. No contributions are added together. Search is limited to indexed sources and mapped terminology.

## Recommendation checks

Search similarity ranks candidates. A mapped route also needs matching work terms. For NNT, select an activity consistent with the objective. The planner retains eligibility questions and survey fields until enough facts are supplied. Recalculate to obtain a recommendation and pathway. Other eligible routes can still be compared when one is pending.

Try “restore a village pond” for a source-only review lead, “Jal Jeevan Mission” for a water listing and “rural housing and toilets” for a conditional convergence lead. Direct category searches return official sources for review. Filtering uses the current mapped vocabulary, so unfamiliar wording can miss a route. See [requirements and regression results](REQUIREMENTS_ANALYSIS.md).


## Current completion work

There are seven scoped official checklists. The additions in app/rural.py cover
one PMAY-G household in Tamil Nadu, PMGSY-IV new connectivity in ordinary Tamil
Nadu plains and completion of approved ongoing JJM 2.0 schemes. These supplement
the four solar and NNT routes. They are partial guideline mappings.

PMAY-G checks the revised ten exclusions, including the income, credit-card and
land thresholds. Estimates cover one household and exclude state additions.
PMGSY-IV checks certified Census 2011 population, distance and previous
connectivity. Special-area thresholds need separate scrutiny. JJM 2.0 checks
SLSSC sanction, IMIS registration, current CIRP/AAP inclusion and the
retrofitting/NRDWP exclusions. New-scheme exceptions need separate scrutiny.
Road and water grants require allocations. No fixed project ceiling is assumed.

### Official references added

- [PMAY-G revision of 14 August 2024](https://pmayg.dord.gov.in/netiay/writereaddata/Circulars/Letter%20to%20all%20States%2014%20Aug%20%281%29.pdf)
- [Government-hosted PMGSY-IV guidelines](https://cdnbbsr.s3waas.gov.in/s3d9ff90f4000eacd3a6c9cb27f78994cf/uploads/2025/04/202504171296783958.pdf)
- [JJM guidelines index](https://jaljeevanmission.gov.in/guidelines)
- [SBM-G guidelines index](https://swachhbharatmission.ddws.gov.in/guidelines)

The DDWS indexes supply new PDFs for archive and review. Discovery is bounded to
20 linked documents per fetched index page. It does not traverse every website
or all historical pagination. Sanitation has a document review workflow, but no
standalone executable mapping has been activated. The [2026 DDWS programme note](https://ejalshakti.gov.in/iwc_2026/images/Note_SBM.pdf) confirms the period through FY 2026–27 and is monitored separately. Operational eligibility, amendments and district allocation still need a verified executable mapping.

### Engine changes

A budget and required eligibility declarations are needed before recommendation.
Ready routes are compared using the smallest known balance, then scheme
contribution and relevance. Partner capital contributes to project coverage
separately from government assistance. Pathway opens the stages for any ready route.

Compliance checks primary-work consistency, requested assistance against eligible
cost, unit limits, evidence and source versions. Audits retain rule and provision
snapshots with the original declarations. A revision during validation blocks a
stale audit. Unverified imports and superseded demo versions cannot be checked.

Housing/water convergence cites JJM 2.0 section 3.3.6.A.vii. It permits connections
to PMAY-G houses from the existing distribution network, excluding creation of a
new network for that purpose. No housing and water grants are added together.

### Reviewing a mapping

Expand a repository source and choose Review mapping. Inspect its PDF and history.
Supply the reviewer, notes, implementation dates, period provision and scheme JSON.
For new sources, the editor starts with identity fields. The officer supplies
verified rules using the ReviewInput and Scheme schemas at /docs.

POST /api/sources/{key}/review validates the source version, fingerprint, archived
page numbers, rule types, scope consistency, clause references and seven stages.
The officer verifies the meaning of the rules and dates. This prototype has no
authentication or reviewer roles. Keep it on localhost.

Unchanged refreshes retain reviewed mappings. Changed bytes suspend them. Newly
collected notices naming a supported route and signalling revision, amendment,
extension or withdrawal suspend that route for review, including another URL.
This uses bounded title/summary patterns and cannot interpret every amendment.
Reviewing a suspended mapping acknowledges its listed notices. History is retained.

### Update operation

The normal server collects at startup and every 24 hours while the server and
computer run. Check official sources now invokes POST /api/sources/refresh.
Download errors are visible in the dashboard and /api/sources.

Standalone collection is also available.

    .venv/bin/python -B -m app.sync

An OS scheduler may invoke this command with the project's absolute working
directory. No external scheduler has been installed. Thread and database-specific
OS file locks prevent overlapping collectors. Failed requests preserve old data.

Transient failures receive up to three attempts. Downloads require trusted hosts,
disallow automatic redirects and enforce byte and time limits. Ordinary files
remain limited to 12 MB. The pinned JJM 2.0 and SBM-G operational PDFs allow 35 MB.
Each index downloads at most four new or least-recently-attempted PDFs per refresh. Other discovered documents remain queued. Pinned executable route PDFs are checked on every refresh. The page limit is 220. Reviewed rural documents prioritise cited pages within the
30-page OCR budget. New indexed documents use embedded text without automatic
OCR. Recognition can misread amounts and non-English text.

### Verification and limitations

There are 58 offline tests covering the added schemes, boundary values, financial
consistency, source changes, review activation, historical audits, concurrency
and retries. Live source checks are separate from the automated suite.

Coverage is concentrated on Tamil Nadu and registered Union sources. It lacks an
officer-reviewed district-wide recall benchmark. Nationwide exhaustive discovery,
arbitrary legal-text interpretation, all scheme exceptions and automatic
multi-programme budget allocation remain incomplete. Forms not identified in the
reviewed provisions require confirmation with the implementing authority.
