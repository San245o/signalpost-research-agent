# Unicode record-framing incident

On 29 November 2026 the entrant received organiser feedback stating that the agent crashed before writing its output, with a line-splitting failure involving a special character in scraped text. No traceback, failing input or evaluated commit was provided. The investigated submitted repository revision is `d718767af5aa4704aae42ab9c4bdcd30e72e56a7`.

## Reproduced defect

`load_manifest` used `str.splitlines()` before decoding JSONL records. That function recognises Unicode NEXT LINE (U+0085), LINE SEPARATOR (U+2028) and PARAGRAPH SEPARATOR (U+2029). These are valid literal characters inside JSON strings. Splitting a file at those characters cuts a string in half, and `json.loads` then raises an unterminated-string error. With two otherwise valid records, the submitted executable exits with code 2 and produces no output file.

The previous serializer also emitted those characters literally, so a downstream `splitlines()` reader could break valid output containing scraped evidence. Several auditing and replay readers had the same assumption. These are agent-side defects independent of the host operating system. The supplied feedback is consistent with this failure class; it does not establish which exact reader the organiser hit.

## Correction

- Parse JSONL using physical LF record boundaries and accept CRLF whitespace. Unicode separators inside strings remain data.
- Escape Unicode separators and unpaired surrogates in serialized JSON records without changing decoded values or captured source bytes. Browser JSONL export follows the same framing rule.
- Read legacy JSONL with literal Unicode separators correctly in auditing, replay and related tools.
- Save one explicit failed terminal envelope per input before optional setup. Finished research replaces those markers. An unexpected coordinator failure retains the last checkpoints and prints its traceback; it still exits unsuccessfully.
- Serialize capture hash/read/write cycles across threads and retry transient binary replacement denials, preserving corruption detection. This separately fixes a Windows duplicate-input capture race exposed by integration validation.

## Verification and scope

The same two-record executable reproduction now returns exit code 0 and emits two terminal envelopes with zero source requests. Since acquisition is disabled in that reproduction, both envelopes explicitly record failed research; they are not fabricated successes.

A separate ordinary-CLI fixture run acquires a company page containing all three Unicode separators, completes both duplicate inputs, preserves their descriptions and verbatim evidence, passes the capture audit and refreshes without false changes. Its network connections are blocked. Explicit LF/CRLF and plain/gzip cases, faithful serialization, legacy-reader compatibility and early setup failures are included in the regression suite. Local results: 160 tests, 159 passed, one optional rendering test skipped.

The earlier Windows/Linux/macOS CI checks did not cover this input class. Their success was insufficient evidence of robustness against arbitrary scraped text. This correction does not retroactively change the failed official result, establish an official score or confirm that the organiser will accept a rerun.
