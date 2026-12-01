import json
import gzip
import hashlib
import ssl
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from signalpost.net import Budget,Client
from signalpost.records import Profile,validate
from signalpost.site_discovery import name_urls,fetch_candidate
from signalpost.web import collect_site
from signalpost.web import Page
from scripts.build_observed_seeds import owners
from signalpost.seeds import load_seeds
from .helpers import ORG,RECORD,response


class SiteDiscovery(unittest.TestCase):
    def discover(self,record,pages,*,candidate_cap=2,page_cap=0):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        profile=Profile(ORG,'fixture',Path(folder.name))
        seen=[]
        def transport(url,headers):
            seen.append(url)
            return response(url,pages[url]) if url in pages else response(url,'',404)
        collect_site(profile,Client(Budget(25,10),ORG,transport=transport),record,
                     candidate_cap=candidate_cap,page_cap=page_cap)
        validate(profile.finish(),profile.captures)
        return profile,seen

    def test_two_same_host_pages_get_separate_identity_checks(self):
        wrong='https://group.no/branches/bergen'
        right='https://group.no/branches/oslo'
        contact=right+'/contact'
        record={**RECORD,'_website_seeds':[wrong,right]}
        profile,seen=self.discover(record,{
            wrong:'<footer>Other AS Organisation number: 974 760 673</footer>',
            right:'<a href="/branches/oslo/contact">Contact</a>',
            contact:f'<footer>Fjord Test AS Organisation number: {ORG}</footer>',
        })
        self.assertIn(wrong,seen)
        site=next(c for c in profile.data['claims'] if c['field']=='official_website')
        self.assertEqual(site['value'],right)
        self.assertEqual(profile.data['website_identity']['source_url'],contact)

    def test_sibling_and_group_contact_cannot_prove_branch_ownership(self):
        branch='https://group.no/branches/bergen'
        other='https://group.no/branches/oslo/contact'
        contact='https://group.no/contact'
        profile,seen=self.discover({
            **RECORD,'_website_seeds':[branch],'_website_proof_pages':[other,contact],
        },{
            branch:f'<h1>Bergen office</h1><a href="{other}">Contact</a><a href="{contact}">Legal</a>',
            other:f'<footer>Fjord Test AS Org.nr {ORG}</footer>',
            contact:f'<footer>Fjord Test AS Org.nr {ORG}</footer>',
        },candidate_cap=1)
        site=next(c for c in profile.data['claims'] if c['field']=='official_website')
        self.assertEqual(site['availability'],'ambiguous')
        self.assertNotIn(other,seen)
        self.assertNotIn(contact,seen)

    def test_root_does_not_borrow_ownership_from_a_branch_contact(self):
        root='https://group.no/'
        contact=root+'branches/oslo/contact'
        profile,seen=self.discover({**RECORD,'_website_seeds':[root],'_website_proof_pages':[contact]},{
            root:f'<h1>Group Directory</h1><a href="{contact}">Oslo Contact</a>',
            contact:f'<footer>Fjord Test AS Org.nr {ORG}</footer>',
        },candidate_cap=1)
        site=next(c for c in profile.data['claims'] if c['field']=='official_website')
        self.assertEqual(site['availability'],'ambiguous')
        self.assertNotIn(contact,seen)

    def test_observed_owner_lead_precedes_speculative_email_domain_but_requires_live_proof(self):
        observed='https://real-brand.no/'
        email='https://mail-company.no/'
        record={**RECORD,'epostadresse':'post@mail-company.no','_website_seeds':[observed],
                '_public_hints':{'provenance':{observed:[{'rule':'exact_owner_org_number'}]}}}
        for org in (ORG,'974760673'):
            profile,seen=self.discover(record,{observed:f'<footer>Org.nr {org}</footer>'},candidate_cap=1)
            site=next(c for c in profile.data['claims'] if c['field']=='official_website')
            self.assertEqual(site['availability'],'available' if org==ORG else 'ambiguous')
            self.assertIn(observed,seen)
            self.assertNotIn(email,seen)

    def test_linked_legal_page_is_visited_under_small_cap_and_foreign_owner_is_withheld(self):
        home='https://fjordtest.no/'
        link='<a href="https://www.facebook.com/fjordtest">Facebook</a>'
        legal=home+'nb/personvern'
        for org in (ORG,'974760673'):
            profile,seen=self.discover({**RECORD,'hjemmeside':home},{
                home:f'<footer>Fjord Test AS Org.nr {ORG}</footer><a href="/news">News</a><a href="{legal}">Personvern</a>',
                legal:f'<footer>Org.nr {org}{link}</footer>',
            },candidate_cap=1,page_cap=1)
            claims=[c for c in profile.data['claims'] if c['field']=='company_profile' and c['availability']=='available']
            self.assertEqual(bool(claims),org==ORG)
            if claims:
                self.assertTrue(any(e['source_url']==legal for e in profile.data['evidence'] if e['id'] in claims[0]['evidence_ids']))
            self.assertIn(legal,seen)
            self.assertNotIn(home+'news',seen)

    def test_candidate_capture_failure_leaves_other_candidates_usable(self):
        damaged='https://first-owner.no/'
        intact='https://second-owner.no/'
        body=f'<footer>Org.nr {ORG}</footer>'
        from signalpost.cache import write_bytes
        def flaky_write(path,data):
            if data==body.encode():
                raise PermissionError('capture directory unavailable')
            write_bytes(path,data)
        with patch('signalpost.cache.write_bytes',side_effect=flaky_write):
            profile,_=self.discover({**RECORD,'_website_seeds':[damaged,intact]},{
                damaged:body,
                intact:f'<footer>Fjord Test AS Org.nr {ORG}</footer>',
            })
        site=next(c for c in profile.data['claims'] if c['field']=='official_website')
        self.assertEqual(site['value'],intact)
        first=profile.data['website_discovery'][0]
        self.assertEqual(first['outcome'],'failed')
        self.assertIn('source capture failed',first['reason'])

    def test_interior_page_can_link_to_legal_page_inside_verified_root_scope(self):
        home='https://fjordtest.no/'
        contact=home+'contact'
        profile,seen=self.discover({**RECORD,'hjemmeside':home},{
            home:f'<footer>Fjord Test AS Org.nr {ORG}</footer><a href="/news">News</a>',
            home+'news':'<a href="/contact">Contact</a>',
            contact:'<a href="https://www.facebook.com/fjordtest">Facebook</a>',
        },candidate_cap=1,page_cap=2)
        self.assertIn(contact,seen)
        self.assertTrue(any(c['field']=='company_profile' and c['availability']=='available'
                            for c in profile.data['claims']))

    def test_domain_plan_prioritises_brand_phrase_and_norwegian_spellings(self):
        urls=name_urls('VAKTMESTER SØR ANLEGG AS')
        self.assertLess(urls.index('https://vaktmestersor.no/'),urls.index('https://vaktmester.no/'))
        self.assertIn('https://vaktmestersoeranlegg.no/',urls)
        self.assertIn('https://nordlys.no/',name_urls('NORDLYS INVEST AS'))

    def test_www_recovery_checks_its_own_robots_and_preserves_tls(self):
        seen=[]
        def transport(url,headers):
            seen.append(url)
            if url.startswith('https://fjordtest.no/'):raise ssl.SSLCertVerificationError('hostname mismatch')
            if url.endswith('/robots.txt'):return response(url,'',404)
            return response(url,f'<footer>Fjord Test AS Org.nr {ORG}</footer>')
        with tempfile.TemporaryDirectory() as folder:
            p=Profile(ORG,'fixture',Path(folder));collect_site(p,Client(Budget(12,10),ORG,transport=transport),{**RECORD,'hjemmeside':'https://fjordtest.no/'},candidate_cap=1,page_cap=0)
            self.assertTrue(any(c['field']=='official_website' and c['value']=='https://www.fjordtest.no/' for c in p.data['claims']))
            self.assertIn('https://www.fjordtest.no/robots.txt',seen)
            self.assertFalse(any(u.startswith('http:') for u in seen))
            validate(p.finish(),p.captures)

    def test_explicit_robots_denial_is_not_bypassed_with_another_hostname(self):
        seen=[]
        def transport(url,headers):seen.append(url);return response(url,'User-agent: *\nDisallow: /')
        client=Client(Budget(12,10),ORG,transport=transport)
        result,attempts=fetch_candidate(client,'https://fjordtest.no/')
        self.assertEqual(result.state,'blocked');self.assertEqual(len(attempts),1)
        self.assertEqual(seen,['https://fjordtest.no/robots.txt'])

    def test_whole_owner_and_registered_leader_with_raw_proof_and_collision_vetoes(self):
        def exercise(body,collision=False):
            tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);root=Path(tmp.name)
            p=Profile(ORG,'fixture',root)
            identity=response('https://data.brreg.no/enhetsregisteret/api/enheter/'+ORG,RECORD)
            p.add('legal_name',RECORD['navn'],identity,json.dumps(RECORD['navn']))
            official=response(identity.url+'/roller',{'role':'DAGL','name':'Ada Fjord'})
            p.add('leader',{'name':'Ada Fjord','role_code':'DAGL','role':'Managing director'},official,official.text)
            def transport(url,headers):
                if url.endswith('/robots.txt'):return response(url,'',404)
                if 'data.brreg.no' in url:
                    rows=[RECORD]
                    if collision:rows.append({**RECORD,'organisasjonsnummer':'974760673'})
                    return response(url,{'page':{'totalPages':1},'_embedded':{'enheter':rows}})
                return response(url,body)
            record={**RECORD,'_website_seeds':['https://different-brand.no/']}
            collect_site(p,Client(Budget(20,10),ORG,transport=transport),record,candidate_cap=1,page_cap=0)
            claims=[c for c in p.data['claims'] if c['field']=='official_website' and c['availability']=='available']
            if claims:validate(p.finish(),root)
            return p,claims
        body='<title>Fjord Test AS - Consulting</title><footer>Fjord Test AS<p>Managing director: Ada Fjord</p></footer>'
        p,claims=exercise(body);self.assertEqual(len(claims),1)
        proofs=[e for e in p.data['evidence'] if e['id'] in claims[0]['evidence_ids']]
        self.assertTrue(any(e['source_url'].endswith('/roller') for e in proofs))
        self.assertTrue(any('<p>Managing director: Ada Fjord</p>'==e['claim_span'] for e in proofs))
        self.assertFalse(exercise(body,True)[1])
        self.assertFalse(exercise('<title>Fjord Test Group AS</title><footer>Ada Fjord</footer>')[1])
        self.assertFalse(exercise('<title>Fjord Test AS</title><footer>© Other Owner AS<p>Ada Fjord</p></footer>')[1])
        self.assertFalse(exercise('<title>Fjord Test AS</title><article>Our customer Ada Fjord</article>')[1])

    def test_registry_listed_placeholder_does_not_become_verified_company_site(self):
        with tempfile.TemporaryDirectory() as folder:
            def transport(url,headers):
                if url.endswith('/robots.txt'):return response(url,'',404)
                return response(url,'<title>Coming Soon</title><h1>Future home of something quite cool.</h1>')
            p=Profile(ORG,'fixture',Path(folder))
            collect_site(p,Client(Budget(12,10),ORG,transport=transport),{**RECORD,'hjemmeside':'https://fjordtest.no/'},candidate_cap=1,page_cap=0)
            self.assertFalse(any(c['field']=='official_website' and c['availability']=='available' for c in p.data['claims']))

    def test_reverse_index_uses_owned_identifiers_and_excludes_agency_customer_and_placeholder(self):
        universe={ORG:RECORD}
        def extract(raw):return owners(Page(response('https://brand.no/',raw)),universe)
        found=extract(f'<footer>Org.nr {ORG}</footer>')
        self.assertEqual(found[0]['organisation_number'],ORG)
        self.assertEqual(found[0]['url'],'https://brand.no/')
        self.assertEqual(len(found[0]['content_sha256']),64)
        self.assertFalse(extract(f'<footer>Website by Fjord Test AS Org.nr {ORG}</footer>'))
        self.assertFalse(extract(f'<footer>Customer: Fjord Test AS Org.nr {ORG}</footer>'))
        self.assertFalse(extract(f'<title>Coming Soon</title><footer>Org.nr {ORG}</footer>'))
        self.assertFalse(extract(f'<footer>Org.nr {ORG} Other owner Org.nr 974760673</footer>'))

    def test_own_observed_index_precedes_old_guesses_and_corruption_falls_back(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);base=root/'base.gz';observed=root/'observed.gz'
            def write(path,row):
                raw=gzip.compress((json.dumps(row)+'\n').encode());path.write_bytes(raw)
                path.with_suffix('.manifest.json').write_text(json.dumps({'archive_sha256':hashlib.sha256(raw).hexdigest()}))
            write(base,{'organisation_number':ORG,'urls':['https://old-guess.no/']})
            write(observed,{'organisation_number':ORG,'urls':['https://real-brand.no/'],
                            'verification_pages':['https://real-brand.no/legal'],'provenance':{'https://real-brand.no/':[{'source_record':'https://real-brand.no/legal','content_sha256':'a'*64,'rule':'exact_owner_org_number'}]}})
            with patch('signalpost.seeds.DEFAULT',base),patch('signalpost.seeds.OBSERVED',observed):
                candidates,report=load_seeds({ORG},path=base)
                self.assertEqual(candidates[ORG],['https://real-brand.no/','https://old-guess.no/'])
                self.assertIn('https://real-brand.no/legal',report['verification_pages'][ORG])
                self.assertEqual(report['company_hints'][ORG]['provenance']['https://real-brand.no/'][0]['content_sha256'],'a'*64)
                observed.write_bytes(b'corrupt')
                candidates,report=load_seeds({ORG},path=base)
                self.assertEqual(candidates[ORG],['https://old-guess.no/'])
                self.assertIn('error',report['observed_index'])
