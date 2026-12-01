import json
import unittest
from tempfile import TemporaryDirectory

from signalpost.company_facts import add_company_facts
from signalpost.records import Profile
from signalpost.web import Page

from .helpers import ORG, RECORD, response


SITE = "https://fjordtest.no/"
FOREIGN = "974760673"


def html_page(body, url=SITE):
    return Page(response(url, body, headers={"content-type": "text/html; charset=utf-8"}))


def organisation(**properties):
    return '<script type="application/ld+json">' + json.dumps({"@type": "Organization", **properties}) + "</script>"


def facts(profile):
    return {claim["field"]: claim["value"] for claim in profile.data["claims"]}


class CompanyFactsTests(unittest.TestCase):
    def setUp(self):
        captures = TemporaryDirectory()
        self.addCleanup(captures.cleanup)
        self.captures = captures.name

    def test_verified_home_publishes_brand_and_generic_contact_with_source_spans(self):
        body = organisation(legalName=RECORD["navn"], name="Fjord Works", vatID=f"NO{ORG}MVA", url=SITE,
                            email="post@fjordtest.no", telephone="+47 55 12 34 56")
        page = html_page(body)
        profile = Profile(ORG, "test", self.captures)
        add_company_facts(profile, page, RECORD, home=page)
        assert facts(profile) == {"public_brand_name": "Fjord Works", "website_email": "post@fjordtest.no",
                                  "website_phone": "+4755123456"}
        for evidence in profile.data["evidence"]:
            assert body[evidence["span_start"]:evidence["span_end"]] == evidence["claim_span"]
        profile.finish()


    def test_contact_page_requires_local_attribution_and_excludes_personal_or_vendor_links(self):
        home = html_page("<h1>Fjord Test</h1>")
        page = html_page(f"""
        <main>
          <div><a href='mailto:info@fjordtest.no'>Team inbox</a></div>
          <section>
            <p>Org.nr. {ORG}</p>
            <a href='mailto:kontakt@fjordtest.no'>Kontakt oss</a>
            <p>Sentralbord: <a href='tel:004755123456'>55 12 34 56</a></p>
            <p>Ada Fjord: <a href='mailto:ada.fjord@fjordtest.no'>Ada Fjord</a>
               <a href='tel:91234567'>Mobil</a></p>
          </section>
          <section><p>Org.nr. {ORG}</p>
            <p>Regnskapsfører: <a href='mailto:office@fjordtest.no'>Revisor</a></p>
          </section>
        </main>
        """, SITE + "kontakt")
        profile = Profile(ORG, "test", self.captures)
        add_company_facts(profile, page, RECORD, home=home)
        assert facts(profile) == {"website_email": "kontakt@fjordtest.no", "website_phone": "+4755123456"}
        assert all(e["source_url"] == SITE + "kontakt" and ORG in e["claim_span"] for e in profile.data["evidence"])


    def test_namesakes_branch_pages_and_generic_headlines_are_not_attributed(self):
        home = html_page("<title>Welcome to Fjord Works</title>" +
                         organisation(name=RECORD["navn"], alternateName="Other Works", url=SITE,
                                      identifier=FOREIGN, email="post@fjordtest.no") +
                         organisation(legalName=RECORD["navn"], name="Branch Works", identifier=ORG,
                                      branchOf={"name": "Other Works"}, telephone="55123456"))
        branch = html_page(organisation(legalName=RECORD["navn"], name="Branch Works",
                                        identifier=ORG, email="post@fjordtest.no"), SITE + "avdeling/oslo")
        profile = Profile(ORG, "test", self.captures)
        add_company_facts(profile, home, RECORD, home=home)
        add_company_facts(profile, branch, RECORD, home=home)
        add_company_facts(profile, branch, RECORD, home=branch)
        assert facts(profile) == {}


    def test_conflicting_values_in_same_source_are_omitted(self):
        home = html_page(organisation(legalName=RECORD["navn"], alternateName="Fjord Works", url=SITE,
                                      email="post@fjordtest.no") +
                         organisation(legalName=RECORD["navn"], alternateName="Fjord Test Works", url=SITE,
                                      email="info@fjordtest.no"))
        profile = Profile(ORG, "test", self.captures)
        add_company_facts(profile, home, RECORD, home=home)
        assert facts(profile) == {}
