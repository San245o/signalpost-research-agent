# Signalpost

Research Norwegian companies from a supplied organisation-number batch. Python 3.11+ and its standard library are sufficient. The default run needs no API key, package installation, private Desktop file or mandatory download.

The same agent and run command support Windows, Linux and macOS. CI checks CLI startup, the offline pipeline and source packaging on all three operating systems with Python 3.11, 3.12 and 3.13, with site packages disabled. On systems where the interpreter is named `python3`, use `python3` in place of `python` in the commands below.

## Run

    python -S run.py --manifest OFFICIAL_BATCH.jsonl --out out --search free

Use the organiser's limits when provided:

    python -S run.py --manifest OFFICIAL_BATCH.jsonl --out out --search free --max-seconds 600 --request-budget 2000

Optional frozen public registry snapshot:

    python -S run.py --manifest BATCH.jsonl --bulk SNAPSHOT.csv.gz --out out --search free

Inputs support JSONL, JSON arrays, CSV, plain organisation numbers and gzip. Input order and duplicate inputs are preserved. A missing optional snapshot falls back to live registry requests.

## Research

Official registry identity, company-only annual accounts, roles, paginated workplaces and registered group relationships anchor the entity. Accounts expose fourteen supported financial fields with their original periods and currencies. Website leads come from registered links, NAV, the bundled export of original public caches, business-email domains and name variants. Rare substantial name tokens, business-type removal and bounded initials supply additional candidates. Every accepted website needs freshly fetched ownership evidence; shared domains, foreign organisation numbers, holding-company conflicts and unresolved namesakes cause abstention.

Free search uses a bounded DuckDuckGo Instant Answer lookup. Its infobox website field and other URLs are candidates, never claim evidence. `--search none` disables search. Paid adapters require an explicit `--search auto|serper|exa|parallel` selection and environment credentials. The default `free` mode never uses paid keys, even if they are present in the environment.

Verified sites lead to contact/about pages, sitemaps, dated company publications, feeds, WordPress and careers/ATS pages. The parser understands nested JSON-LD graphs and references, scoped microdata (including itemref), RDFa and common business subtypes. A readable main-content fallback supplies a company description when metadata is absent; navigation, cookie notices and customer testimonials are excluded.

Hiring acquisition supports linked public Teamtailor, Greenhouse (US/EU), Lever (US/EU), Ashby, Personio XML, Recruitee and Workable listings, plus supported embedded career arrays. Each ad retains its exact source span and captured linking chain. HTML role cards and explicit inline recruitment ads remain observations until stronger evidence is found. A separate bounded individual-ad pass checks named employers, closures and expiry, including readable career URL slugs. The shared Jobbnorge listing requires exact employer and registered place matches. Fresh NAV ads can independently lead to an ATS listing; a NAV link alone never assigns all agency jobs to a client. `--nav-pages 0` disables both shared NAV and Jobbnorge acquisition.

Wrong tenants, prospect pools, expired advertisements and generic careers headings are withheld. Open-at-retrieval status requires the supported employer and ad checks; missing publication dates remain unknown. Modification and creation times never substitute for publication dates. Recruiter advertisements do not establish employment at the agency. Dated advice and product articles remain distinct from company announcements.

TLS uses system trust plus the bundled, hash-checked Mozilla CA data. Certificate and hostname verification remain enforced. DNS addresses are public-validated and pinned; redirects repeat policy checks. Transient network failures receive bounded retries. Robots rules use the most-specific agent group and longest path match, with wildcards, terminal anchors and Allow ties. Failed robots retrieval never grants crawl permission. An unreachable HTTPS candidate can try its bare/`www` counterpart; each hostname gets independent DNS, TLS and robots checks. Explicit robots denials stop recovery, and no HTTP downgrade is introduced.

## Cache and refresh

The original public-cache export, public registry screening aggregates and our own observed-domain index are active. Build them from original source files:

    python -S scripts/build_cache.py --original-cache PATH/TO/local-cache

The build reads an explicit allowlist, opens SQLite read-only and exports URL/UUID candidates, source hashes and screening counts. It does not export reference profiles, evaluation answers, ratings or credentials. It also reads the original public registry CSV and NAV snapshot beside `local-cache` when present. Cached facts are never passed off as fresh evidence. See [source declarations](docs/SOURCES.md).

Build or resume the independent reverse index from an explicit public host list:

    python -S scripts/build_observed_seeds.py --domains PUBLIC_DOMAINS.json --universe PUBLIC_UNIVERSE.jsonl.gz --state runs/website-index --out data/observed-website-seeds.jsonl.gz --limit 500 --requests 1500 --seconds 300

The resumable builder checks permitted live pages for ownership-labelled organisation numbers, ranking contact, about, privacy and terms pages and reading up to three ownership pages. `--limit 0` processes the supplied host list within the request/time budget. It exports candidate URLs, owner-page pointers, acquisition times and hashes. Raw page captures stay in local state. Its bundled results are re-fetched and verified at runtime. The observed index is optional and hash-checked; this release improves the builder without expanding its bundled ten-company observed index.

`--no-candidate-map` disables the bundled leads and screening. Missing/corrupt optional data degrades to live discovery. `--cache-dir cache` optionally reuses successful HTTP responses with original acquisition times; `--fresh` bypasses that response cache. `--snapshots history` shares refresh history across runs. Failed refreshes retain supported prior facts with visible stale flags. Supported individual-ad closure evidence removes that ad and cites both observations. Cross-company social-account collisions are withheld, including stale carry-forward; duplicate inputs for the same legal entity are preserved.

## Output and verification

`submission.jsonl` and `envelopes.jsonl` contain identical flat terminal envelopes, exactly one per input. Each has `run`, `claims`, `evidence`, `summary`, `changes`, `errors` and `operations`. Available claims cite captured bytes, retrieval times and verbatim spans. Candidate/rejection ledgers are separate files. The offline viewer uses a small `index.html` plus profiles in `data/companies/`, loaded when opened, compared or exported. Keep that folder beside the HTML file. Output replacement retries temporary Windows permission errors while preserving the previous complete file; persistent filesystem denial is still reported.

Briefs bind sentences to claims and evidence, check numeric/quoted support, prioritize actionable observations and demote stale facts. The viewer provides six research topics, cited briefs, financial cards, reporting-period selection, registered leadership/locations/group relationships, a dated publication timeline and explicit hiring relationships. Search, evidence filters, sorting, two-to-four-company comparison, evidence dialogs and full-profile JSONL export work offline. Research run supports bounded screens for hiring, verified websites, registered municipality, NOK revenue thresholds and top revenue/employee counts. Changes shows supported refresh differences and evidence. Company/tab and run-view links survive reload. Derived ratios require matching periods and currencies; every displayed metric cites its underlying filings. Unknown and stale observations stay visible. The layout supports keyboard navigation, mobile screens and dark mode.

    python -S -m unittest discover -s tests -t .
    python -S scripts/audit_output.py out --expected 100
    python -S scripts/package_source.py

Optional browser rendering uses the separately pinned `requirements-browser.txt` and `--browser`. Default research stays static and keyless. See [verification](docs/VERIFICATION.md) and [limitations](docs/LIMITATIONS.md). Local tests and publication counts do not establish official accuracy, recall, qualification or ranking.

## Submission and showcase

Agent: **Signalpost Research Agent 3.4**. Default research uses no LLM, paid API or third-party Python package. Expected external API/model fees are **US$0 per official run** in the default keyless mode; evaluator compute and network costs are excluded. Optional paid adapters stay disabled unless explicitly selected.

[100-company smoke and validation report](docs/VERIFICATION.md) · [Machine-readable verification](docs/verification.json) · [Models, APIs, cache provenance and licences](docs/SOURCES.md)

[JBOX product showcase](https://signalpost-builderr-sankeerth-preview.sites.jboxai.com/) is the existing separately deployed showcase. Its deployment and historical sample data are separate from this agent release. The current agent also writes its own offline research viewer to `out/index.html`.

Version 3.4 prioritises observed ownership leads and recovers public brands and general contact channels when the source identifies the exact company. The verification report includes the paired 100-company live smoke and a saved-source replay of the final runtime. Historical results are identified by version.

Version 3.4 retains the Unicode JSONL framing and per-input failure checkpoints introduced in 3.2. The [incident report](docs/UNICODE-INCIDENT.md) documents the reproduced failure in the previously submitted code, the correction and its verification. Historical results remain separately labelled.
