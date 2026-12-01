"""One shared read of the public board; exact employer and registered place gates."""
import re
from datetime import datetime,timezone
from .registry import json_document
from .ats import issuer_matches
from .careers import advertised_role,is_recruiter,BAD
from .net import clean_url,host_of
from .web import parse_date,words

URL='https://publicapi.jobbnorge.no/v3/Jobs'


class JobbnorgeIndex:
    def __init__(self):
        self.response=None;self.rows=[];self.spans={};self.error=None;self.by_name={}

    def build(self,client):
        try:
            response=client.get(URL,retries=0)
            if response.status!=200:
                self.error='Public board unavailable';return
            data,spans=json_document(response)
            rows=data.get('jobs') if isinstance(data,dict) else None
            if not isinstance(rows,list):
                self.error='Unrecognised public board response';return
            by_name={}
            for index,row in enumerate(rows):
                if not isinstance(row,dict):continue
                employer=row.get('department') if row.get('regardDepartmentAsEmployer') is True else row.get('employer')
                if isinstance(employer,dict):employer=employer.get('name')
                from .web import company_words
                if isinstance(employer,str):by_name.setdefault(tuple(company_words(employer)),[]).append((index,row,employer))
            self.rows=rows;self.spans=spans;self.by_name=by_name;self.response=response
        except (ValueError,TypeError,IndexError):self.error='Public board could not be parsed'

    def add_jobs(self,profile,record):
        if self.response is None:return
        names=[record.get('navn',''),*record.get('_operating_names',[])]
        units=[c['value'] for c in profile.data['claims'] if c['field']=='workplace' and c['availability']=='available' and isinstance(c['value'],dict)]
        names.extend(u.get('name','') for u in units)
        addresses=[record.get('forretningsadresse') or {},*[u.get('address') or {} for u in units]]
        towns={' '.join(words(a.get(k))) for a in addresses for k in ('kommune','poststed') if a.get(k)}
        postcodes={str(a['postnummer']) for a in addresses if a.get('postnummer')}
        today=datetime.now(timezone.utc).date()
        from .web import company_words
        candidates={i:(i,r,n) for name in names for i,r,n in self.by_name.get(tuple(company_words(name)),[]) if issuer_matches(n,{'navn':name})}
        for index,row,employer in list(candidates.values())[:20]:
            locations=row.get('locations') or []
            if not isinstance(locations,list):continue
            place_ok=any(isinstance(p,dict) and (str(p.get('zipCode') or p.get('postcode') or '') in postcodes or
                         ' '.join(words(p.get('municipality'))) in towns) for p in locations)
            if not place_ok:continue
            title=row.get('title');url=clean_url(row.get('link') or '')
            if not isinstance(title,str) or BAD.search(title) or row.get('internal') or row.get('isInternal'):continue
            if not url or host_of(url) not in {'www.jobbnorge.no','jobbnorge.no'} or not re.search(r'/stilling/\d+',url):continue
            published=parse_date(row.get('publicationDate'));expiry=parse_date(row.get('deadline'))
            if row.get('publicationDate') and not published:continue
            if published and published>today or expiry and expiry<today:continue
            if row.get('deadline') and not expiry and not re.search(r'snarest|løpende|as soon',str(row['deadline']),re.I):continue
            advertised_role(profile,record,title,url,self.response,self.spans[('jobs',index)],posted=published,expires=expiry,
                            source_class='public_job_board',method='jobbnorge_exact_employer_and_registered_place')
            claim=next(c for c in profile.data['claims'] if c['field']=='hiring_signal' and c['availability']=='available' and c['value'].get('url')==url)
            if not is_recruiter(record):claim['value'].update(relationship='employer_verified_open_ad',direct_employer_verified=True,
                employer_name=employer,status='listed_open_at_retrieval',board='jobbnorge.no')

    def report(self):return {'entries':len(self.rows),'error':self.error}
