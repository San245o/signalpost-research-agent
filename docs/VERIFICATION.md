# Verification

## Recall and company attribution, version 3.4 — 1 December 2026

Version 3.4 tries ownership-observed leads ahead of speculative candidates, evaluates distinct paths on a shared domain, and follows more relevant legal and contact pages within the verified site or branch. Exact-entity organisation markup and legal contact blocks can supply a public brand and general email or phone. Ambiguous and cross-company candidates are withheld. The Unicode parser and per-input checkpoints remain in the default CLI.

Two keyless live runs used the same previously selected 100-company manifest, 14 workers, a 300-second deadline and a 2,000-request cap. The source audit checked bytes, citation spans and one terminal envelope per input.

| Measurement | 3.3 baseline | 3.4 |
| --- | ---: | ---: |
| Completed companies | 100 | 100 |
| Company errors | 0 | 0 |
| Verified websites | 15 | 15 |
| Companies with public profiles | 10 | 10 |
| Companies with a website description | 14 | 14 |
| Companies with hiring evidence | 1 | 1 |
| Companies with dated external activity | 2 | 2 |
| Companies with a general website email | 0 | 3 |
| Companies with a general website phone | 0 | 1 |
| Companies with a public brand name | 0 | 1 |
| Outbound attempts | 1,337 | 1,280 |
| Elapsed research time | 186.8 s | 170.0 s |

The five added claims cover three companies. Live responses and timings can vary between runs. An offline replay of the revised run’s captures reproduced the website, public profile, brand and contact claims and completed all 100 inputs. It passed the saved-source and envelope audit with zero company errors. The release runtime fingerprint matches both runs.

The standard-library suite ran 195 tests on Python 3.12.10 on Windows. 194 passed and one optional browser rendering test was skipped. See [verification.json](verification.json) for the runtime fingerprint and results. These measurements describe local acquisition and evidence integrity. Builderr’s official recall and precision require its checked fact collection and evaluation.

## Acquisition and research viewer, version 3.3 — 29 November 2026

The implementation adds public Ashby, Personio XML, Recruitee and Workable adapters alongside Teamtailor, Greenhouse and Lever, EU board routes, supported embedded career arrays, exact-employer/place Jobbnorge matching and a fresh NAV-to-ATS discovery route. A bounded individual-ad pass verifies employer identity, closure and expiry, including readable career slugs. Robots matching now supports specific agent groups, longest paths, Allow ties, wildcards and terminal anchors. Registry group relationships and fourteen separate-entity financial fields retain exact source spans and existing entity/period/currency gates.

Briefs carry claim keys and source links, check numeric/quoted support and demote stale observations. The viewer loads source-rich profiles on demand, retains full-profile comparison/export, adds run-wide screens and cited refresh differences, and preserves company/tab/run views in links. Shared social-account collisions are withheld across legal entities, including refresh-carried values; repeated inputs are retained. The independent cache builder now ranks up to three ownership pages and supports resuming the entire supplied host list. The bundled observed index remains ten companies.

`python -S -m unittest discover -s tests -t . -q` ran **184 tests: 183 passed and one optional rendering test was skipped**, locally on Windows with Python 3.12.10 and site packages disabled. The 24 new regression cases include public provider shapes, future/unlisted/wrong-tenant ads, NAV agency isolation, embedded board traversal, readable career slugs, body-only employer proof, structured employer/expiry contradictions, closure refresh, exact Jobbnorge employer/place and department semantics, group-tree scope, stale/social collisions, summary support and split viewer payloads. The existing Unicode framing, source integrity, duplicate input, budget and failure-checkpoint cases remain in the suite.

A synthetic integration exercise ran three stages over three input positions representing two companies: initial acquisition, unchanged repeat and supported ad closure. Each stage produced three completed envelopes without company errors, used 33 of 60 allowed outbound attempts and passed the saved-source/hash/span/output audit. The closure stage withheld the closed job and cited both observations. Real network connections were blocked. These are generated source fixtures, not real-company accuracy or coverage measurements.

A separate headless Edge/Playwright check passed on that output with no browser errors: index-only initial loading plus one company profile, six tabs, keyboard focus, reporting periods, comparison, source quotes, duplicate-aware search, complete selected-profile export, claim-based questions, run-wide financial screening and citations, research-view reload, refresh evidence, desktop, all tabs at 390px without horizontal overflow, and dark mode. Playwright is an optional developer tool; it is not imported by the default runtime. Reproduce viewer checks with `python scripts/check_viewer.py OUT` after generating a suitable multi-company output.

The source archive includes the new runtime modules, regression cases and required source/licence notices; local comparison material, captures and credentials remain excluded. Current runtime fingerprints and verification scope are in [verification.json](verification.json); the prior Unicode report is retained in [verification-3-2.json](verification-3-2.json).

No new live 100/1000-company benchmark, official evaluation, current cross-platform CI result or measured coverage gain is claimed for version 3.3. The existing CI matrix is configured for Windows/Linux/macOS and Python 3.11–3.13; this unpushed change was checked locally. Historical 100-company results below belong to version 3.1.

## Unicode transport correction, version 3.2

The previously submitted code was reproduced with a valid two-record JSONL manifest containing Unicode line separators inside a metadata string. It exited with code 2 before creating submission.jsonl. The corrected executable accepts that same file and writes one terminal envelope per input. This zero-request entrypoint reproduction intentionally has no acquired company facts and emits failed research states; it establishes parsing and output behavior only.

The focused CLI integration separately fetches source fixtures through the ordinary transport, preserves literal Unicode in scraped descriptions and evidence, emits completed results for duplicate inputs, passes the source audit and remains unchanged on repeat execution. It blocks actual network connections. Legacy files containing literal Unicode separators are also read correctly. A simulated coordinator setup failure leaves complete per-input failed checkpoints and the original traceback.

160 tests ran locally: 159 passed and one optional rendering test was skipped. The Unicode cases cover U+0085, U+2028 and U+2029; LF and CRLF; plain and gzip inputs; output round trips; legacy output auditing; refresh; and durable failure checkpoints. Concurrent duplicate-input validation also exposed a Windows capture read/write race. Capture existence/hash/write cycles now share bounded in-process locks and binary replacement retries transient permission errors. Existing capture-corruption checks remain enabled.

The exact organiser traceback, input and evaluated commit were not supplied. This is a reproduced defect consistent with the reported class of failure, not proof of the organiser's exact call stack. See [the incident report](UNICODE-INCIDENT.md). The earlier 100-company evidence below belongs to version 3.1; it is not a new version 3.2 live benchmark.

## Earlier verification, version 3.1

This release adds nested JSON-LD reference resolution, scoped microdata/RDFa and business subtypes, readable company-description fallback, explicit inline recruitment advertisements and linked public Greenhouse/Lever boards. The research viewer now presents cited business-question briefs, financial cards, six topic tabs, readable facts, hiring relationships and a dated activity timeline. It retains search, comparison, evidence inspection and export.

155 regression tests ran: 154 passed and one optional rendering test was skipped. Consequential new cases cover nested scopes and source spans, itemref ownership, RDFa identity, boilerplate exclusion, inline advertisement requirements/expired ads, real website-to-board-to-API acquisition with wrong-tenant/prospect rejection, derived-metric currency/period gates and summary citation validation.

The initial GitHub run exposed a platform-dependent CSV test fixture: the test wrote host-default newlines but always expected CRLF. The fixture now writes explicit LF and CRLF bytes in both plain and gzip snapshots and checks the parsed multiline cell and complete captured evidence bytes. No parser behavior was changed for this correction.

The CI matrix covers Windows, Linux and macOS with Python 3.11, 3.12 and 3.13. Each job starts the CLI, runs the offline pipeline regression suite and builds the source archive with Python's `-S` flag, without installing third-party packages. Matrix failures remain independent so every platform reports its own result.

The current runtime was exercised offline against responses captured by our previous 100-company live run. All 100 completed with zero company errors; all 15 verified websites and 10 companies with public profiles were retained. Company descriptions increased from 12 to 14 and companies with an observed job advertisement from zero to one. The recovered inline advertisement is labelled as an observation, with no invented publication date or confirmed current status. All source hashes, verbatim spans, summary citations and output aliases passed validation. Six new URLs were unavailable in the saved response set. This replay measures extraction/integration on existing captures; it is not a fresh live benchmark or an independent accuracy estimate.

The viewer passed a separate headless browser check using all 100 profiles: six tabs, period selection, sorting, comparison, evidence dialog and exact quotes, keyboard navigation, search, selected-company JSONL export, cited answers, deep links, desktop and all mobile topic layouts without page overflow, and dark mode. No JavaScript errors were recorded. Desktop and mobile screenshots were visually inspected.

The focused live run re-fetched VEXTI's public website and recovered its inline carpenter advertisement with the required role, qualifications and application instruction. It completed with zero company errors in 21 outbound requests. All 19 captures passed hash/span/citation checks. The advertisement has an observation date and explicitly unconfirmed direct-employer/current-status semantics.

The source package is checked in an extracted folder with Python -S and network access blocked. Both bundled-cache and missing-custom-cache fixture modes emit a completed, evidence-valid terminal envelope. Required candidate assets, hash-pinned trust data and licence notices are checked against their manifests. The package excludes research, run outputs, private inputs and credentials. Detailed results and runtime hashes are recorded in verification.json.

The previous version 3.0 fresh 100-company smoke remains the latest full live cohort: 100 completed, zero company errors, 15 websites, 10 companies with 14 public profile links, seven company publications, and no hiring claims, using 1,308 requests in 294.859 seconds. Those timing/coverage figures belong to 3.0. The current release has the saved-source integration above and a focused live check; they must not be presented as a new 100-company live run.

The observed-domain index remains an initial 160-host acquisition with 10 exact-owner candidate pairs, independently reverified at runtime. Brand discovery, social coverage, unsupported job formats and JavaScript-only sources remain incomplete. The 1,000-company scale check has not run. No local test establishes official qualification, factual precision/recall, ranking, or guaranteed execution on inaccessible sources or filesystems.
