"""Acquisition regressions: ownership, provider formats, source replay and publication."""
import copy
import json
import tempfile
import unittest
from datetime import date,timedelta
from pathlib import Path
from signalpost.ats import collect_feed,feed_links
from signalpost.brief import support_problems
from signalpost.careers import verify_ad,inline_ads
from signalpost.jobbnorge import JobbnorgeIndex
from signalpost.job_boards import embedded
from signalpost.net import Budget,Client
from signalpost.publication import guard_batch,scrub_addresses
from signalpost.records import Profile,validate,refresh
from signalpost.registry import group_relationships
from signalpost.robots import RobotsPolicy
from signalpost.site_discovery import name_urls,legal_pages
from signalpost.site_crawl import crawl_verified_site
from signalpost.viewer import write_site
from signalpost.web import Page
from .helpers import ORG,RECORD,response


class AcquisitionUpgrade(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.profile=Profile(ORG,'upgrade',self.root/'sources')
        self.future=(date.today()+timedelta(days=90)).isoformat()

    def page(self,html,url='https://fjordtest.no/karriere'):
        return Page(response(url,html,headers={'content-type':'text/html; charset=utf-8'}))

    def test_robots_longest_rule_queries_and_product_groups(self):
        policy=RobotsPolicy('User-agent: *\nDisallow: /\nAllow: /$\nAllow: /public/\nDisallow: /public/private*\nUser-agent: SignalpostRetry\nDisallow: /admin\nDisallow: /*?secret=*'.split('\n'))
        self.assertTrue(policy.can_fetch('OtherBot','https://fixture.no/'))
        self.assertFalse(policy.can_fetch('OtherBot','https://fixture.no/private'))
        self.assertTrue(policy.can_fetch('OtherBot','https://fixture.no/public/story'))
        self.assertFalse(policy.can_fetch('OtherBot','https://fixture.no/public/private-1'))
        self.assertTrue(policy.can_fetch('SignalpostRetry/1.0','https://fixture.no/private'))
        self.assertFalse(policy.can_fetch('SignalpostRetry/1.0','https://fixture.no/?secret=x'))

    def test_robots_equal_rules_allow_unicode_and_percent_octets(self):
        policy=RobotsPolicy(['User-agent: *','Disallow: /ærlig','Allow: /%C3%A6rlig','Disallow: /a%2Fb'])
        self.assertTrue(policy.can_fetch('Bot','https://fixture.no/ærlig'))
        self.assertFalse(policy.can_fetch('Bot','https://fixture.no/a%2fb'))
        self.assertTrue(policy.can_fetch('Bot','https://fixture.no/a/b'))

    def test_robots_failed_retrieval_stays_closed(self):
        client=Client(Budget(10,10),ORG,transport=lambda u,h:response(u,'',503))
        self.assertFalse(client._permitted('https://fixture.no/'))

    def exercise_feed(self,board,api,body):
        home=self.page('<a href="'+board+'">Careers</a>')
        target=next(url for url,_ in feed_links(home) if url==api)
        collect_feed(self.profile,response(target,body),RECORD,'https://fjordtest.no/',provenance=[(home.response,home.raw)])
        return [c for c in self.profile.data['claims'] if c['field']=='hiring_signal' and c['availability']=='available']

    def test_ashby_unlisted_future_and_wrong_tenant_are_withheld(self):
        board='https://jobs.ashbyhq.com/fjordtest';api='https://api.ashbyhq.com/posting-api/job-board/fjordtest'
        job={'title':'Software engineer','jobUrl':board+'/one','publishedAt':date.today().isoformat(),'isListed':True}
        jobs=self.exercise_feed(board,api,{'jobs':[job,{**job,'jobUrl':board+'/two','isListed':False},
            {**job,'jobUrl':board+'/three','publishedAt':self.future},{**job,'jobUrl':'https://jobs.ashbyhq.com/other/four'}]})
        self.assertEqual(len(jobs),1);self.assertFalse(jobs[0]['value']['direct_employer_verified'])
        validate(self.profile.finish(),self.profile.captures)

    def test_recruitee_named_employer_and_department_are_not_interchangeable(self):
        board='https://fjordtest.recruitee.com';api=board+'/api/offers/'
        jobs=self.exercise_feed(board,api,{'company':{'name':'Fjord Test AS'},'offers':[
            {'title':'Software engineer','careers_url':board+'/o/engineer','published_at':date.today().isoformat()},
            {'title':'Åpen søknad','careers_url':board+'/o/open'}]})
        self.assertEqual(len(jobs),1);self.assertTrue(jobs[0]['value']['direct_employer_verified'])
        other=Profile(ORG,'other',self.root/'other')
        source=response(board,'<h1>Fjord Test AS</h1>')
        collect_feed(other,response(api,{'company':{'name':'Fjord Test Holding AS'},'offers':[{'title':'Software engineer','careers_url':board+'/o/engineer'}]}),RECORD,board,provenance=[(source,source.text)])
        self.assertFalse(other.data['claims'])

    def test_personio_created_time_is_not_publication_time(self):
        board='https://fjordtest.jobs.personio.com';api=board+'/xml'
        body='<workzag-jobs><position><id>123</id><name>Software engineer</name><subcompany>Fjord Test AS</subcompany><office>Bergen</office><createdAt>2020-01-01</createdAt></position></workzag-jobs>'
        jobs=self.exercise_feed(board,api,body)
        self.assertEqual(len(jobs),1);self.assertNotIn('date',jobs[0]['value'])
        validate(self.profile.finish(),self.profile.captures)

    def test_workable_public_widget_is_scoped_to_linked_account(self):
        board='https://apply.workable.com/fjordtest';api='https://apply.workable.com/api/v1/widget/accounts/fjordtest'
        jobs=self.exercise_feed(board,api,{'company':{'name':'Fjord Test AS'},'jobs':[
            {'title':'Software engineer','url':board+'/j/ONE/','published_on':date.today().isoformat()},
            {'title':'Other engineer','url':'https://apply.workable.com/other/j/TWO/'}]})
        self.assertEqual(len(jobs),1);validate(self.profile.finish(),self.profile.captures)

    def test_greenhouse_eu_keeps_modified_date_unknown(self):
        board='https://job-boards.eu.greenhouse.io/fjordtest';api='https://boards-api.eu.greenhouse.io/v1/boards/fjordtest/jobs'
        jobs=self.exercise_feed(board,api,{'jobs':[{'title':'Software engineer','absolute_url':board+'/jobs/1234','internal_job_id':1,'updated_at':'2026-01-01'}]})
        self.assertEqual(len(jobs),1);self.assertNotIn('date',jobs[0]['value'])

    def test_nav_link_does_not_assign_agency_tenant_to_client(self):
        api='https://api.ashbyhq.com/posting-api/job-board/agency'
        source=response('https://pam-stilling-feed.nav.no/api/v1/feedentry/a',{'applicationUrl':'https://jobs.ashbyhq.com/agency/one'})
        collect_feed(self.profile,response(api,{'jobs':[{'title':'Software engineer','jobUrl':'https://jobs.ashbyhq.com/agency/other','isListed':True}]}),RECORD,'',provenance=[(source,source.text)])
        self.assertFalse(self.profile.data['claims'])

    def test_embedded_career_array_keeps_real_span(self):
        body='<script src="https://cdn.homerun.co/widget.js"></script><script>window.data={"jobs":[{"title":"Software engineer","url":"/software-engineer","status":"published"}]};</script>'
        page=self.page(body,'https://jobs.fjordtest.no/')
        self.assertEqual(embedded(self.profile,page,RECORD,[(page.response,page.raw)]),1)
        validate(self.profile.finish(),self.profile.captures)

    def test_linked_embedded_board_is_reached_through_site_crawl(self):
        board='https://fjordtest.homerun.co/'
        home=self.page('<a href="'+board+'">Careers</a>','https://fjordtest.no/')
        body='<script src="https://cdn.homerun.co/widget.js"></script><script>{"jobs":[{"title":"Software engineer","url":"/software-engineer","status":"published"}]}</script>'
        def transport(url,headers):
            if url.endswith('/robots.txt'):return response(url,'',404)
            return response(url,body if url==board else 'Not found',200 if url==board else 404)
        crawl_verified_site(self.profile,Client(Budget(20,10),ORG,transport=transport),RECORD,home,page_cap=1)
        jobs=[c for c in self.profile.data['claims'] if c['field']=='hiring_signal']
        self.assertEqual(len(jobs),1);self.assertFalse(jobs[0]['value']['direct_employer_verified'])
        validate(self.profile.finish(),self.profile.captures)

    def test_individual_ad_requires_employer_in_content_and_checks_closure(self):
        source=self.page('<a href="/karriere/stilling/engineer">Software engineer</a>')
        candidate={'title':'Software engineer','url':'https://fjordtest.no/karriere/stilling/engineer','response':source.response,'span':source.raw}
        body='<main><h1>Software engineer</h1><p>Fjord Test AS</p><p>Arbeidsoppgaver: utvikling.</p><p>Kvalifikasjoner: erfaring.</p><p>Søk nå</p></main>'
        self.assertEqual(verify_ad(self.profile,self.page(body,candidate['url']),RECORD,'https://fjordtest.no/',candidate),'open')
        claim=self.profile.data['claims'][0];self.assertTrue(claim['value']['direct_employer_verified'])
        self.assertNotIn('date',claim['value']);validate(self.profile.finish(),self.profile.captures)
        footer_only=body.replace('<p>Fjord Test AS</p>','')+'<footer>Fjord Test AS</footer>'
        self.assertEqual(verify_ad(self.profile,self.page(footer_only,candidate['url']),RECORD,'https://fjordtest.no/',candidate),'unknown')
        self.assertEqual(verify_ad(self.profile,self.page(body+'<p>Stillingen er besatt.</p>',candidate['url']),RECORD,'https://fjordtest.no/',candidate),'closed')

    def test_two_inline_ads_have_individual_evidence_anchors(self):
        block='<p>Arbeidsoppgaver: utvikling. Kvalifikasjoner: erfaring. Send din søknad.</p>'
        page=self.page('<main><h1>Fjord Test AS</h1><h2>Software engineer</h2>'+block+'<h2>Project manager</h2>'+block+'</main>')
        inline_ads(self.profile,page,RECORD,'https://fjordtest.no/')
        jobs=[c for c in self.profile.data['claims'] if c['field']=='hiring_signal']
        self.assertEqual(len(jobs),2);self.assertNotEqual(jobs[0]['value']['url'],jobs[1]['value']['url'])
        validate(self.profile.finish(),self.profile.captures)

    def test_individual_ad_structured_employer_and_expiry_veto_body(self):
        source=self.page('<a href="/karriere/engineer">Software engineer</a>')
        candidate={'title':'Software engineer','url':'https://fjordtest.no/karriere/engineer','response':source.response,'span':source.raw}
        body='<main><h1>Software engineer</h1><p>Fjord Test AS. Arbeidsoppgaver: utvikling. Kvalifikasjoner: erfaring. Søk nå.</p></main>'
        for extra,outcome in [({'validThrough':'2020-01-01'},'closed'),
                              ({'hiringOrganization':{'name':'Other Employer AS'}},'unknown'),
                              ({'hiringOrganization':{'taxID':'974760673'}},'unknown')]:
            data={'@type':'JobPosting',**extra}
            page=self.page(body+'<script type="application/ld+json">'+json.dumps(data)+'</script>',candidate['url'])
            self.assertEqual(verify_ad(self.profile,page,RECORD,'https://fjordtest.no/',candidate),outcome)
        self.assertFalse(self.profile.data['claims'])

    def test_readable_career_slug_is_checked_before_publication(self):
        home=self.page('<main><h1>Fjord Test AS</h1><a href="/karriere/software-engineer">Software engineer</a></main>','https://fjordtest.no/karriere')
        seen=[]
        def transport(url,headers):
            seen.append(url)
            if url.endswith('/robots.txt'):return response(url,'',404)
            if url.endswith('/karriere/software-engineer'):
                return response(url,'<main><h1>Software engineer</h1><p>Fjord Test AS. Arbeidsoppgaver: utvikling. Kvalifikasjoner: erfaring. Søk nå.</p></main>')
            return response(url,'Not found',404)
        crawl_verified_site(self.profile,Client(Budget(20,10),ORG,transport=transport),RECORD,home,page_cap=0)
        jobs=[c for c in self.profile.data['claims'] if c['field']=='hiring_signal']
        self.assertEqual(len(jobs),1);self.assertTrue(jobs[0]['value']['direct_employer_verified'])
        self.assertIn('https://fjordtest.no/karriere/software-engineer',seen)
        validate(self.profile.finish(),self.profile.captures)

    def test_supported_job_closure_is_not_carried_forward(self):
        r=response('https://fjordtest.no/karriere/engineer','Software engineer')
        self.profile.add('hiring_signal',{'title':'Software engineer','url':r.url},r,r.text,'company_owned')
        old=self.profile.finish();refresh(old,self.root/'snapshots',self.profile.captures)
        current=Profile(ORG,'closed',self.profile.captures)
        closed=response(r.url,'This position is closed.')
        eid=current.evidence(closed,closed.text,'company_owned',method='individual_ad_closed_or_gone')
        current.data['job_closures']=[{'claim_key':old['claims'][0]['claim_key'],'evidence_ids':[eid],'reason':'Closed in the individual ad'}]
        env=current.finish();refresh(env,self.root/'snapshots',current.captures)
        self.assertFalse(any(c['field']=='hiring_signal' and c['availability']=='available' for c in env['claims']))
        change=next(c for c in env['changes'] if c['type']=='closed_job')
        self.assertTrue(change['previous_evidence_ids']);self.assertEqual(change['evidence_ids'],[eid])
        validate(env,current.captures)

    def test_stale_action_is_demoted_below_current_identity(self):
        r=response('https://fjordtest.no/','Fjord Test AS Software engineer')
        self.profile.add('legal_name','Fjord Test AS',r,r.text)
        self.profile.add('hiring_signal',{'title':'Software engineer','url':r.url},r,r.text,'company_owned')
        self.profile.data['claims'][-1]['stale']=True
        env=self.profile.finish()
        self.assertIn('legal_name',env['summary']['sentences'][0]['fields'])

    def test_jobbnorge_needs_exact_employer_and_registered_place(self):
        board=JobbnorgeIndex()
        body={'jobs':[{'id':1,'title':'Software engineer','employer':'Fjord Test AS','deadline':self.future,
              'link':'https://www.jobbnorge.no/ledige-stillinger/stilling/123','locations':[{'municipality':'Bergen'}]},
              {'id':2,'title':'Wrong office engineer','employer':'Fjord Test AS','deadline':self.future,
              'link':'https://www.jobbnorge.no/ledige-stillinger/stilling/124','locations':[{'municipality':'Oslo'}]}]}
        board.build(Client(Budget(10,10),ORG,transport=lambda u,h:response(u,body)))
        board.add_jobs(self.profile,RECORD)
        self.assertEqual(len(self.profile.data['claims']),1);validate(self.profile.finish(),self.profile.captures)

    def test_jobbnorge_respects_explicit_department_employer_flag(self):
        board=JobbnorgeIndex()
        row={'title':'Software engineer','employer':'Fjord Test AS','department':'Another Legal AS',
             'deadline':self.future,'locations':[{'municipality':'Bergen'}]}
        body={'jobs':[{**row,'regardDepartmentAsEmployer':False,'link':'https://www.jobbnorge.no/ledige-stillinger/stilling/125'},
                      {**row,'regardDepartmentAsEmployer':True,'link':'https://www.jobbnorge.no/ledige-stillinger/stilling/126'}]}
        board.build(Client(Budget(10,10),ORG,transport=lambda u,h:response(u,body)))
        board.add_jobs(self.profile,RECORD)
        jobs=[c for c in self.profile.data['claims'] if c['field']=='hiring_signal']
        self.assertEqual(len(jobs),1);self.assertTrue(jobs[0]['value']['url'].endswith('/125'))

    def test_group_structure_has_to_contain_requested_entity(self):
        body={'organisasjonsnummer':'974760673','navn':'Parent AS','children':[{'organisasjonsnummer':ORG,'navn':'Fjord Test AS','parentOrganisasjonsnummer':'974760673','children':[]}]}
        client=Client(Budget(10,10),ORG,transport=lambda u,h:response(u,body))
        record={**RECORD,'erIKonsern':True};group_relationships(self.profile,client,record)
        self.assertEqual(self.profile.data['claims'][0]['value']['relationship'],'parent')
        validate(self.profile.finish(),self.profile.captures)
        other=Profile('997770234','other',self.root/'other');group_relationships(other,client,record)
        self.assertFalse(other.data['claims'])

    def test_batch_collision_includes_carried_claims_but_not_duplicate_inputs(self):
        r=response('https://fjordtest.no/','https://facebook.com/fjordtest')
        self.profile.add('company_profile',r.text,r,r.text,'company_owned')
        first=self.profile.finish();duplicate=copy.deepcopy(first)
        self.assertFalse(guard_batch([first,duplicate]))
        other=copy.deepcopy(first);other['organisation_number']='974760673';other['claims'][0]['stale']=True
        guard_batch([first,other])
        for env in (first,other):
            self.assertFalse(any(c['field']=='company_profile' and c['availability']=='available' for c in env['claims']))
            validate(env,self.profile.captures)

    def test_summary_citations_reject_mutated_numbers_and_prioritise_action(self):
        r=response('https://data.brreg.no/','Fjord Test AS 1000000 2025')
        self.profile.add('legal_name','Fjord Test AS',r,r.text)
        self.profile.add('revenue',{'amount':1000000,'currency':'NOK'},r,r.text,period='2025')
        env=self.profile.finish();sentence=env['summary']['sentences'][0]
        self.assertIn('revenue',sentence['fields']);self.assertTrue(sentence['claim_keys']);self.assertTrue(sentence['sources'])
        self.assertTrue(support_problems({**sentence,'text':sentence['text'].replace('1,000,000','9,999,999')},env['claims']))

    def test_legal_page_plan_and_missing_business_name_variants(self):
        page=self.page('<a href="/contact/team">Contact</a><a href="/contact">Contact</a><a href="/privacy">Privacy</a><a href="/about">About</a>')
        plan=legal_pages(page)
        self.assertLess(plan.index('https://fjordtest.no/privacy'),plan.index('https://fjordtest.no/contact'))
        self.assertIn('https://bryggeparken.no/',name_urls('HOTEL BRYGGEPARKEN AS'))
        self.assertIn('https://gpc.no/',name_urls('GARDERMOEN PERISHABLE CENTER AS',initials=True))

    def test_lazy_viewer_splits_source_payload_and_preserves_duplicate_positions(self):
        r=response('https://data.brreg.no/','Fjord Test AS')
        self.profile.add('legal_name','Fjord Test AS',r,r.text)
        env=self.profile.finish();env['evidence'][0]['claim_span']='UNIQUE_HEAVY_SOURCE_RECEIPT'
        output=self.root/'viewer';write_site(output,[env,copy.deepcopy(env)],{'requests_used':1})
        index=(output/'index.html').read_text(encoding='utf-8')
        self.assertNotIn('UNIQUE_HEAVY_SOURCE_RECEIPT',index)
        self.assertIn('UNIQUE_HEAVY_SOURCE_RECEIPT',(output/'data/companies/0.js').read_text(encoding='utf-8'))
        self.assertTrue((output/'data/companies/1.js').exists())
        self.assertIn('renderRefresh',index);self.assertIn('screenRun',index)


if __name__=='__main__':unittest.main()
