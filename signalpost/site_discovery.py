"""Bounded domain plans and hostname recovery; every result remains a lead."""
import ipaddress
import re
from urllib.parse import unquote,urlsplit,urlunsplit
from .net import clean_url


def name_urls(name,*,initials=False):
    from .web import company_words,LEGAL
    tokens=company_words(name)
    if not tokens:return []
    joined=''.join(tokens);out=[]
    def add(label,tld='no'):
        if 3<=len(label)<=60 and not label.isdigit():
            url=clean_url('https://'+label+'.'+tld+'/')
            if url and url not in out:out.append(url)
    add(joined)
    if len(tokens)>1:add('-'.join(tokens))
    # A leading brand phrase is more useful than its generic first word.
    if len(tokens)>=3:add(''.join(tokens[:2]))
    connectors=[t for t in tokens if t not in {'og','and'}]
    if connectors!=tokens:add(''.join(connectors))
    generic={'holding','holdings','invest','investment','investering','capital','kapital',
             'eiendom','eiendommer','property','properties','gruppen','group','drift','norge','norway'}
    shortened=[t for t in connectors if t not in generic]
    if shortened and shortened!=connectors:
        add(''.join(shortened))
        if len(shortened)>1:add('-'.join(shortened))
    # Norwegian names use both the short and expanded ASCII spellings.
    expanded=name.casefold().replace('æ','ae').replace('ø','oe').replace('å','aa')
    alt=''.join(company_words(expanded))
    if alt!=joined:add(alt)
    accented=re.findall(r'[^\W_]+',name.casefold(),re.U)
    while accented and accented[-1] in LEGAL:accented.pop()
    if ''.join(accented)!=joined:add(''.join(accented))
    add(joined,'com')
    add(joined+'-as')
    business={'hotel','hotell','restaurant','restauranten','advokatfirma','advokatfirmaet','byggmester','malermester','tannlege'}
    brand=[t for t in tokens if t not in business]
    if brand and brand!=tokens:add(''.join(brand))
    if ' - ' in name:
        head=''.join(company_words(name.split(' - ',1)[0]))
        if head:add(head)
    if initials and 2<=len(connectors)<=5:add(''.join(t[0] for t in connectors))
    if len(tokens)>1 and len(tokens[0])>=5 and tokens[0] not in generic:
        add(tokens[0])
    return out[:16]


LEGAL_PURPOSES = (
    r'kontakt|contact',
    r'om[-_]oss|about|impressum|ledelse|leadership',
    r'personvern|privacy',
    r'vilkår|vilkar|terms|legal|betingelser',
)


def page_in_scope(url, home):
    """A path-scoped or query-scoped company site cannot lend its proof to siblings."""
    from .web import same_site
    if not same_site(url, home):
        return False
    target, base = urlsplit(url), urlsplit(home)
    if base.scheme == 'https' and target.scheme != 'https':
        return False
    if base.query and target.query != base.query:
        return False
    path = unquote(target.path).rstrip('/')
    scope = unquote(base.path).rstrip('/')
    if any(part in {'.', '..'} for part in path.split('/')):
        return False
    return not scope or path == scope or path.startswith(scope + '/')


def legal_page_in_scope(url, home):
    if not page_in_scope(url, home):
        return False
    if urlsplit(home).path.strip('/'):
        return True
    parts = unquote(urlsplit(url).path).strip('/').split('/')
    if len(parts) > 1 and re.fullmatch(r'[a-z]{2}(?:-[a-z]{2})?', parts[0], re.I):
        parts.pop(0)
    # A host's global contact page may be localised; a branch contact page
    # belongs to that branch and cannot establish ownership of the host root.
    return len(parts) == 1 or bool(re.fullmatch(r'(?:kontakt|contact|om[-_]oss|about|legal)', parts[0], re.I))


def legal_pages(page,hints=(),*,home=None):
    """Prefer one page of each purpose before duplicate contact links."""
    source = urlsplit(page.response.url)
    scope = home or urlunsplit((source.scheme, source.netloc, '/', '', ''))
    ranked=[]
    for order,(url,node) in enumerate(page.links()):
        if not legal_page_in_scope(url,scope) or re.search(r'\.(?:pdf|docx?|zip)(?:[?]|$)',url,re.I):continue
        label=(unquote(urlsplit(url).path)+' '+node.text()).lower()
        purpose=next((i for i,pattern in enumerate(LEGAL_PURPOSES) if re.search(pattern,label)),None)
        if purpose is not None:ranked.append((purpose,order,url))
    result=[];seen=set()
    for purpose,order,url in sorted(ranked):
        if purpose not in seen:result.append(url);seen.add(purpose)
    result.extend(url for _,_,url in sorted(ranked) if url not in result)
    return list(dict.fromkeys([u for u in hints if legal_page_in_scope(u,scope)]+result))


def fetch_candidate(client,url):
    """Retry an unreachable HTTPS hostname with/without www, without downgrading.

    An explicit robots denial or reachable server response stops recovery.
    Each alternative independently passes DNS, TLS and robots checks in Client.
    """
    first=client.get(url,retries=0);attempts=[(url,first)]
    p=urlsplit(url)
    if first.status or p.scheme!='https' or not p.hostname:return first,attempts
    reason=first.error.lower()
    if 'robots policy disallows' in reason or 'downgrade' in reason:return first,attempts
    if client.budget.remaining()<=0 or client.budget.clock()>=client.deadline:return first,attempts
    host=p.hostname
    try:ipaddress.ip_address(host);return first,attempts
    except ValueError:pass
    other=host[4:] if host.startswith('www.') else 'www.'+host
    candidate=clean_url(urlunsplit((p.scheme,other,p.path or '/',p.query,'')))
    if not candidate:return first,attempts
    result=client.get(candidate,retries=0);attempts.append((candidate,result))
    return result,attempts
