"""Public career-site formats. Tenants must be linked by a verified company page."""
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from urllib.parse import urlsplit
from .net import clean_url, host_of
from .registry import json_document
from .web import parse_date
from .careers import BAD, advertised_role, is_recruiter

TOKEN = re.compile(r'^[A-Za-z0-9_-]{1,80}$')


def endpoint(url):
    url=clean_url(url)
    if not url:return None
    parts=urlsplit(url);host=host_of(url);segments=parts.path.strip('/').split('/');tenant=segments[0]
    if host.endswith('.teamtailor.com') and host.split('.')[0] not in {'www','app','api'}:
        return 'https://'+host+'/jobs.json'
    if host in {'boards.greenhouse.io','job-boards.greenhouse.io','boards.eu.greenhouse.io','job-boards.eu.greenhouse.io'}:
        from urllib.parse import parse_qs
        tenant=(parse_qs(parts.query).get('for') or [tenant])[0]
        if TOKEN.fullmatch(tenant):return 'https://'+('boards-api.eu.greenhouse.io' if '.eu.' in host else 'boards-api.greenhouse.io')+'/v1/boards/'+tenant+'/jobs'
    if host in {'jobs.lever.co','jobs.eu.lever.co'} and TOKEN.fullmatch(tenant):
        return 'https://'+('api.eu.lever.co' if '.eu.' in host else 'api.lever.co')+'/v0/postings/'+tenant+'?mode=json'
    if host=='jobs.ashbyhq.com' and TOKEN.fullmatch(tenant):
        return 'https://api.ashbyhq.com/posting-api/job-board/'+tenant
    if re.fullmatch(r'[a-z0-9-]+\.jobs\.personio\.(?:de|com)',host):
        return 'https://'+host+'/xml'
    if re.fullmatch(r'[a-z0-9-]+\.recruitee\.com',host) and host.split('.')[0] not in {'www','api','app'}:
        return 'https://'+host+'/api/offers/'
    if host=='apply.workable.com' and TOKEN.fullmatch(tenant) and tenant not in {'j','api','accounts'}:
        return 'https://apply.workable.com/api/v1/widget/accounts/'+tenant
    return None


def identity(url):
    host=host_of(url);path=urlsplit(url).path
    if host=='api.ashbyhq.com' and (m:=re.fullmatch(r'/posting-api/job-board/([\w-]+)',path)):
        return 'ashby',m[1],'https://jobs.ashbyhq.com/'+m[1]+'/'
    if re.fullmatch(r'[a-z0-9-]+\.jobs\.personio\.(?:de|com)',host) and path=='/xml':
        return 'personio',host,'https://'+host+'/'
    if re.fullmatch(r'[a-z0-9-]+\.recruitee\.com',host) and path.rstrip('/')=='/api/offers':
        return 'recruitee',host,'https://'+host+'/'
    if host=='apply.workable.com' and (m:=re.fullmatch(r'/api/v1/widget/accounts/([\w-]+)',path)):
        return 'workable',m[1],'https://apply.workable.com/'+m[1]+'/'
    return None


def publish(profile,response,record,provenance,row,span,provider,allowed):
    from .ats import issuer_matches
    title=row.get('title');url=clean_url(row.get('url'));today=datetime.now(timezone.utc).date()
    if not isinstance(title,str) or not 3<=len(title)<=180 or BAD.search(title):return 0
    if not url or not allowed(url) or row.get('listed') is False:return 0
    if str(row.get('status','')).lower() in {'closed','archived','draft','internal','inactive','unpublished'}:return 0
    posted=parse_date(row.get('published'));expiry=parse_date(row.get('expires'))
    if row.get('published') and not posted or row.get('expires') and not expiry:return 0
    if posted and posted>today or expiry and expiry<today:return 0
    employer=row.get('employer')
    names=[record.get('navn',''),*record.get('_operating_names',[])]
    exact=bool(employer) and any(issuer_matches(employer,{'navn':name}) for name in names)
    if provenance and all(host_of(source.url)=='pam-stilling-feed.nav.no' for source,_ in provenance) and not exact:return 0
    if not employer:
        from .web import company_words
        info=identity(response.url)
        labels=host_of(response.url).split('.')
        while len(labels)>2 and labels[0] in {'www','jobs','careers','karriere'}:labels.pop(0)
        token=info[1].split('.')[0] if info else labels[0]
        if re.sub(r'[^a-z0-9]','',token.lower()) not in {''.join(company_words(n)) for n in names}:return 0
    if employer and not exact and not is_recruiter(record):return 0
    advertised_role(profile,record,title,url,response,span,posted=posted,expires=expiry,
                    provenance=provenance,source_class='company_ats_page',method='public_'+provider+'_listing',
                    advertised_employer=employer)
    claim=next(c for c in profile.data['claims'] if c['field']=='hiring_signal' and c['availability']=='available' and c['value'].get('url')==url)
    if exact and not is_recruiter(record):
        claim['value'].update(relationship='employer_verified_open_ad',direct_employer_verified=True,
                              employer_name=employer,status='listed_open_at_retrieval')
    if row.get('location'):claim['value']['location']=row['location']
    return 1


def collect(profile,response,record,provenance):
    info=identity(response.url)
    if not info:return None
    provider,tenant,board=info
    # Require a captured page/link of this very tenant in the verified chain.
    if not any(span and (identity(source.url)==info or endpoint(source.url)==response.url or
               any(endpoint(u)==response.url for u in re.findall(r'https?://[^\s<>"\']+',span)))
               for source,span in provenance):return 0
    total=0
    if provider=='personio':
        try:root=ET.fromstring(response.text)
        except ET.ParseError:return 0
        blocks=re.findall(r'<position\b[^>]*>.*?</position\s*>',response.text,re.S|re.I)
        nodes=[n for n in root.iter() if n.tag.rsplit('}',1)[-1]=='position']
        if len(nodes)!=len(blocks):return 0
        for node,span in list(zip(nodes,blocks))[:100]:
            value=lambda key:next((''.join(n.itertext()).strip() for n in node if n.tag.rsplit('}',1)[-1]==key),'')
            ident=value('id')
            if not ident.isdigit():continue
            row={'title':value('name'),'url':board+'job/'+ident,'employer':value('subcompany') or None,
                 'location':value('office')}
            total+=publish(profile,response,record,provenance,row,span,provider,lambda u:host_of(u)==tenant and urlsplit(u).path.startswith('/job/'))
        return total
    try:data,spans=json_document(response)
    except (ValueError,IndexError,TypeError):return 0
    if not isinstance(data,dict):return 0
    key={'ashby':'jobs','recruitee':'offers','workable':'jobs'}[provider]
    rows=data.get(key)
    if not isinstance(rows,list):return 0
    for index,item in enumerate(rows[:100]):
        if not isinstance(item,dict):continue
        employer=None
        if provider=='ashby':
            row={'title':item.get('title'),'url':item.get('jobUrl'),'published':item.get('publishedAt'),
                 'listed':item.get('isListed',False),'location':item.get('location')}
            allowed=lambda u:host_of(u)=='jobs.ashbyhq.com' and urlsplit(u).path.startswith('/'+tenant+'/')
        elif provider=='recruitee':
            company=data.get('company') or {};employer=company.get('name') if isinstance(company,dict) else None
            row={'title':item.get('title'),'url':item.get('careers_url'),'published':item.get('published_at'),
                 'status':item.get('status'),'employer':employer,'location':item.get('location')}
            allowed=lambda u:host_of(u)==tenant and urlsplit(u).path.startswith('/o/')
        else:
            company=data.get('company') or {};employer=company.get('name') if isinstance(company,dict) else None
            row={'title':item.get('title'),'url':item.get('url') or item.get('shortlink'),
                 'published':item.get('published_on'),'status':item.get('state'),'employer':employer}
            allowed=lambda u:host_of(u)=='apply.workable.com' and (urlsplit(u).path.startswith('/'+tenant+'/j/') or urlsplit(u).path.startswith('/j/'))
        total+=publish(profile,response,record,provenance,row,spans[(key,index)],provider,allowed)
    return total


def embedded(profile,page,record,provenance):
    """Read a Homerun career page's embedded public vacancy list, never its API."""
    if not re.search(r'homerun\.(?:co|hr)',page.raw,re.I):return 0
    total=0;decoder=json.JSONDecoder()
    for match in re.finditer(r'["\'](?:jobs|job_openings|jobOpenings)["\']\s*:\s*(?=\[)',page.raw):
        try:items,end=decoder.raw_decode(page.raw,match.end())
        except ValueError:continue
        if not isinstance(items,list):continue
        for item in items[:100]:
            if not isinstance(item,dict):continue
            from urllib.parse import urljoin
            url=urljoin(page.response.url,str(item.get('url') or item.get('job_url') or ''))
            row={'title':item.get('title'),'url':url,'published':item.get('published_at'),
                 'status':item.get('status'),'listed':item.get('is_published',True)}
            total+=publish(profile,page.response,record,provenance,row,page.raw[match.end():end],
                           'homerun',lambda u:host_of(u)==host_of(page.response.url) and bool(urlsplit(u).path.strip('/')))
    return total
