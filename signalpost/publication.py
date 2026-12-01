"""Final publication checks across a batch, including refresh-carried claims."""
import re
from urllib.parse import urlsplit
from .net import host_of


def key(url):
    from .web import canonical_social
    try:found=canonical_social(url)
    except (ValueError,TypeError):found=None
    return (found[0] if found else str(url)).rstrip('/').lower()


def guard_batch(envelopes):
    owners={}
    for env in envelopes:
        for claim in env['claims']:
            if claim['field']=='company_profile' and claim['availability']=='available':
                owners.setdefault(key(claim['value']),set()).add(env['organisation_number'])
    shared={url for url,orgs in owners.items() if len(orgs)>1}
    changed=[]
    for env in envelopes:
        affected=False
        for claim in env['claims']:
            if claim['field']=='company_profile' and claim['availability']=='available' and key(claim['value']) in shared:
                claim.update(value=None,availability='ambiguous',confidence=0,evidence_ids=[],
                             reason='The same account is claimed by multiple legal entities; exclusive ownership is unresolved')
                claim.pop('stale',None);affected=True
        if affected:
            from .records import summarize,claim_key
            for claim in env['claims']:
                if claim['field']=='company_profile' and claim['availability']=='ambiguous':claim['claim_key']=claim_key(claim)
            # Withdrawal is an uncertainty correction, not a verified deletion.
            env['changes']=[c for c in env.get('changes',[]) if c['field']!='company_profile']
            env.setdefault('refresh',{})['stale_claim_count']=sum(bool(c.get('stale')) for c in env['claims'])
            from .records import canonical,semantic_claims
            import hashlib
            env['refresh']['content_sha256']=hashlib.sha256(canonical(sorted(semantic_claims(env))).encode()).hexdigest()
            env['refresh']['unchanged']=env['refresh']['content_sha256']==env['refresh'].get('previous_content_sha256')
            env['summary']=summarize(env);changed.append(env)
    return changed


def scrub_addresses(env):
    """Remove unverified address fields; prose and original evidence stay distinct."""
    verified={}
    exact=set()
    for claim in env['claims']:
        if claim['availability']!='available':continue
        value=claim['value'];url=value if isinstance(value,str) else value.get('url') if isinstance(value,dict) else None
        if url and str(url).startswith(('https://','http://')) and claim['field'] in {'official_website','company_profile','hiring_signal','dated_activity','annual_report_pdf'}:
            exact.add(str(url));verified.setdefault(host_of(url),set()).add(claim['field'])
    def allowed(url):
        host=host_of(url)
        if host in {'data.brreg.no','pam-stilling-feed.nav.no','publicapi.jobbnorge.no'}:return True
        if url in exact:return True
        # Arbitrary pages of shared/social platforms are never admitted by host alone.
        return bool(verified.get(host)=={'official_website'}) and urlsplit(url).path in {'','/'}
    def visit(value):
        if isinstance(value,list):return [visit(v) for v in value]
        if not isinstance(value,dict):return value
        out={}
        for name,item in value.items():
            if name in {'website','homepage','registry_website','candidate_url'} and isinstance(item,str) and not allowed(item):continue
            if name in {'checked_sources','pages_checked'} and isinstance(item,list):
                out[name]=[visit(v) for v in item if not isinstance(v,str) or allowed(v)]
            else:out[name]=visit(item)
        return out
    # The evidence archive is intentionally untouched: these are source receipts,
    # not assertions that every URL printed inside a document belongs to us.
    for name in list(env):
        if name not in {'evidence','summary','changes'}:env[name]=visit(env[name])
    return env
