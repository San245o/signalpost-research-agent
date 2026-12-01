"""Order cited facts for decisions and expose changes, timeline and collection gaps."""
import re


def scalar_strings(value):
    if isinstance(value,dict):return [s for v in value.values() for s in scalar_strings(v)]
    if isinstance(value,list):return [s for v in value for s in scalar_strings(v)]
    return [] if value is None or isinstance(value,bool) else [str(value)]


def support_problems(sentence,claims):
    """Check identities, source references, quoted passages and numeric support.

    This is a template regression guard, not a factual or entity-identity oracle.
    """
    by_key={c.get('claim_key'):c for c in claims}
    keys=sentence.get('claim_keys',[])
    if not keys or any(k not in by_key for k in keys):return ['Unresolved sentence claim']
    used=[by_key[k] for k in keys]
    ids={e for c in used for e in c['evidence_ids']}
    if not sentence.get('evidence_ids') or not set(sentence['evidence_ids'])<=ids:return ['Unresolved sentence evidence']
    strings=[s for c in used for s in scalar_strings(c['value'])]+[str(c.get('reporting_period','')) for c in used]
    values=[float(c['value']['amount']) for c in used if isinstance(c['value'],dict) and isinstance(c['value'].get('amount'),(int,float))]
    for a in values:
        for b in values:
            if b:strings.extend([f'{(a/b-1)*100:+.1f}%',f'{a/b*100:.1f}%'])
        strings.append(f'{a:,.0f}')
    strings.extend(str(n) for n in range(len(used)+1))
    def numbers(text):return {str(float(n.replace(',',''))) for n in re.findall(r'\d[\d,]*(?:\.\d+)?',text)}
    allowed=set().union(*(numbers(s) for s in strings))
    problems=['Unsupported number'] if not numbers(sentence['text'])<=allowed else []
    for quote in re.findall(r'"([^"\n]+)"',sentence['text']):
        if not any(quote in s for s in strings):problems.append('Unsupported quotation')
    return problems


def enrich_summary(summary,env):
    claims=[c for c in env['claims'] if c['availability']=='available']
    evidence={e['id']:e for e in env['evidence']}
    dropped=0
    kept=[]
    for sentence in summary['sentences']:
        # Older/manual envelopes can lack claim keys; attach the exact matching
        # source-backed fields before applying the same check.
        if not sentence.get('claim_keys'):
            sentence['claim_keys']=[c['claim_key'] for c in claims if c.get('claim_key') and c['field'] in sentence['fields'] and set(c['evidence_ids'])&set(sentence['evidence_ids'])]
        if support_problems(sentence,claims):dropped+=1;continue
        sentence['sources']=[{'url':evidence[e]['source_url'],'retrieved_at':evidence[e]['retrieved_at']}
                             for e in sentence['evidence_ids'] if e in evidence]
        kept.append(sentence)
    def base_rank(s):
        fields=set(s['fields'])
        if 'hiring_signal' in fields:
            used=[c for c in claims if c.get('claim_key') in s['claim_keys']]
            return 0 if any(not c['value'].get('relationship') or c['value'].get('direct_employer_verified') for c in used) else 6
        if 'dated_activity' in fields:
            used=[c for c in claims if c.get('claim_key') in s['claim_keys']]
            return 1 if any(c['value'].get('activity_kind')=='company_announcement' for c in used) else 7
        if fields & {'revenue','annual_result'}:return 2
        if 'legal_name' in fields:return 3
        if fields & {'business_description','site_description'}:return 4
        return 5
    def rank(s):
        used=[c for c in claims if c.get('claim_key') in s['claim_keys']]
        return base_rank(s)+(20 if used and any(c.get('stale') for c in used) else 0)
    summary['sentences']=sorted(kept,key=rank)
    summary['text']=' '.join(s['text'] for s in summary['sentences'])
    summary['lead']=summary['sentences'][:3]
    from .synthesis import business_sections
    summary['sections']=business_sections(env,summary['sentences'])
    summary['timeline']=sorted([{'date':c['value'].get('date'),'text':c['value'].get('title'),
                                'kind':c['value'].get('activity_kind') or c['value'].get('publisher_type'),
                                'claim_keys':[c['claim_key']],'evidence_ids':c['evidence_ids'],'stale':bool(c.get('stale'))}
                               for c in claims if c['field']=='dated_activity' and isinstance(c['value'],dict) and c['value'].get('date')],
                               key=lambda item:item['date'],reverse=True)[:15]
    summary['gaps']=[{'field':c['field'],'state':c['availability'],'reason':c.get('reason','No supported value'),
                     'evidence_ids':[]} for c in env['claims'] if c['availability']!='available' and c['field'] in summary['unknowns']]
    summary['checks']={'sentences_checked':len(kept)+dropped,'unsupported_dropped':dropped}
    summary['method']='Deterministic claim-bound brief; source-linked sentences and arithmetic support checks'
