"""JSON records use physical LF delimiters, never Unicode text boundaries."""
import json
import re

# JSON escapes ASCII controls already. These Unicode separators are also treated
# as newlines by str.splitlines(); surrogates cannot be written as UTF-8 bytes.
_UNSAFE_LITERAL = re.compile('[\u0085\u2028\u2029\ud800-\udfff]')


def dumps(value):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False)
    return _UNSAFE_LITERAL.sub(lambda match: '\\u%04x' % ord(match[0]), text)


def iter_records(text):
    # JSONL permits LF and CRLF record delimiters. json.loads accepts the
    # remaining CR as whitespace; U+0085/U+2028/U+2029 inside strings stay data.
    for line in text.split('\n'):
        if line.strip():
            yield json.loads(line)
