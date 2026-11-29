"""Real Unicode in source text must survive parsing, publication and refresh."""
import contextlib
import gzip
import io
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch
from signalpost import cli
from signalpost.inputs import load_manifest
from signalpost.jsonl import dumps, iter_records
from signalpost.records import validate
from scripts.audit_output import audit
from .helpers import ORG, RECORD, response, official_transport


SEPARATORS = '\u0085\u2028\u2029'


class UnicodeTransport(unittest.TestCase):
    def test_valid_jsonl_strings_are_not_split_at_unicode_separators(self):
        with tempfile.TemporaryDirectory() as folder:
            for separator in SEPARATORS:
                for newline in ('\n', '\r\n'):
                    for compressed in (False, True):
                        with self.subTest(separator=repr(separator), newline=repr(newline), gzip=compressed):
                            path=Path(folder)/('batch.jsonl.gz' if compressed else 'batch.jsonl')
                            rows=[{'organisation_number':ORG,'scraped_text':'before'+separator+'after'},
                                  {'organisation_number':'bad'}, {'organisation_number':ORG}]
                            raw=(newline.join(json.dumps(row,ensure_ascii=False) for row in rows)+newline).encode()
                            path.write_bytes(gzip.compress(raw) if compressed else raw)
                            got=load_manifest(path)
                            self.assertEqual([item['organisation_number'] for item in got],[ORG,'bad',ORG])
                            self.assertFalse(got[1]['input_valid'])

    def test_new_records_round_trip_even_for_naive_splitlines_consumers(self):
        text='Norwegian æøå; NEL\u0085line\u2028paragraph\u2029; controls\v\f\x1c\x1d\x1e; surrogate\ud800'
        row={'value':text};encoded=dumps(row)
        encoded.encode('utf-8')
        self.assertEqual(json.loads(encoded),row)
        self.assertEqual(len(encoded.splitlines()),1)
        self.assertIn('æøå',encoded)
        self.assertTrue(all(separator not in encoded for separator in SEPARATORS))

    def test_legacy_records_keep_literal_unicode_inside_values(self):
        rows=[{'scraped_text':'before'+separator+'after'} for separator in SEPARATORS]
        legacy='\r\n'.join(json.dumps(row,ensure_ascii=False) for row in rows)+'\r\n'
        self.assertEqual(list(iter_records(legacy)),rows)

    def test_cli_scraped_unicode_output_audit_and_repeat_preserve_every_input(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);manifest=root/'batch.jsonl';out=root/'out'
            records=[{'organisation_number':ORG,'scraped_text':'source'+SEPARATORS+'text'},
                     {'organisation_number':ORG}]
            manifest.write_bytes(('\n'.join(json.dumps(row,ensure_ascii=False) for row in records)+'\n').encode())
            description='Vi leverer programvare og rådgivning for norske bedrifter. '+SEPARATORS+' Original source text.'
            body=f'<meta name="description" content="{description}"><footer>Fjord Test AS Org.nr: {ORG}</footer>'
            seen=[]
            def transport(url,headers):
                seen.append(url)
                if url.endswith('/robots.txt'):return response(url,'',404)
                if url=='https://fjordtest.no/':return response(url,body)
                if url=='https://data.brreg.no/enhetsregisteret/api/enheter/'+ORG:
                    return response(url,{**RECORD,'hjemmeside':'https://fjordtest.no/'})
                if 'data.brreg.no' in url:return official_transport(url,headers)
                return response(url,'',404)
            original=cli.run_batch
            def local_run(*args,**kwargs):return original(*args,transport=transport,**kwargs)
            command=['--manifest',str(manifest),'--out',str(out),'--search','none','--nav-pages','0',
                     '--no-candidate-map','--page-cap','0','--candidate-cap','1','--max-seconds','15']
            with patch.object(cli,'run_batch',side_effect=local_run),patch.object(socket.socket,'connect',side_effect=AssertionError('Unexpected live request')):
                for run in range(2):
                    self.assertEqual(cli.main(command),0)
                    raw=(out/'submission.jsonl').read_bytes();text=raw.decode('utf-8')
                    rows=[json.loads(line) for line in text.splitlines()]
                    self.assertEqual(len(rows),len(records));self.assertEqual(raw,(out/'envelopes.jsonl').read_bytes())
                    for row in rows:
                        self.assertEqual(row['run']['terminal_status'],'completed',row['errors']);self.assertFalse(row['errors'])
                        value=next((c['value'] for c in row['claims'] if c['field']=='site_description' and c['availability']=='available'),None)
                        self.assertIsNotNone(value,seen)
                        self.assertEqual(value,description);validate(row,out/'sources')
                        if run:self.assertTrue(row['refresh']['unchanged']);self.assertEqual(row['changes'],[])
                    self.assertTrue(audit(out,expected=len(records))['passed'])
            # A valid legacy JSONL file may still contain literal Unicode breaks.
            legacy='\n'.join(json.dumps(row,ensure_ascii=False) for row in rows)+'\n'
            for name in ('submission.jsonl','envelopes.jsonl'):(out/name).write_bytes(legacy.encode('utf-8'))
            self.assertTrue(audit(out,expected=len(records))['passed'])

    def test_unexpected_setup_failure_keeps_terminal_checkpoint_and_traceback(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);manifest=root/'batch.jsonl';out=root/'out'
            manifest.write_bytes((dumps({'organisation_number':ORG})+'\n'+dumps({'organisation_number':'bad'})+'\n').encode())
            stderr=io.StringIO()
            with patch('signalpost.runner.load_seeds',side_effect=RuntimeError('Unexpected setup failure')),contextlib.redirect_stderr(stderr):
                self.assertEqual(cli.main(['--manifest',str(manifest),'--out',str(out)]),1)
            self.assertIn('RuntimeError: Unexpected setup failure',stderr.getvalue())
            rows=list(iter_records((out/'submission.jsonl').read_text(encoding='utf-8')))
            self.assertEqual(len(rows),2)
            self.assertEqual((out/'submission.jsonl').read_bytes(),(out/'envelopes.jsonl').read_bytes())
            for row in rows:self.assertEqual(row['run']['terminal_status'],'failed');validate(row)
