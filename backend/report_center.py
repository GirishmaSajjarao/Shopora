"""Indexed, administrator-owned organization for original Quality Lab reports."""
from datetime import date
import hashlib
import os
import io
import json
import math
import re
from statistics import mean
from typing import Literal
from zipfile import ZipFile

from fastapi import Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

LABELS = {
    'smoke':'Smoke Tests', 'api':'API Regression', 'llm':'Live AI Assertions',
    'promptfoo-offline':'Promptfoo Offline', 'promptfoo':'Promptfoo Live',
    'deepeval':'DeepEval','ragas':'Ragas','browser':'Playwright','pytest':'Pytest',
    'uncategorized':'Uncategorized',
}
LEGACY = (
    ('backend smoke checks','smoke'), ('http endpoint regression','api'),
    ('live gemini response assertions','llm'), ('live ai response assertions','llm'),
    ('promptfoo 0.125.1 offline','promptfoo-offline'), ('promptfoo','promptfoo'),
    ('deepeval','deepeval'), ('ragas','ragas'), ('playwright','browser'), ('pytest','pytest'),
)
FIELDS = ('framework','metric','dataset','execution','provider','model','evaluation_mode','execution_id',
          'created','outcome','duration','passed','failed','controls','controls_failed','score','title','search','cohort')
ENVIRONMENTS = {'direct','direct_render','github_actions','local_worker','offline'}


def finite(value):
    return type(value) in (int,float) and math.isfinite(value)


def summary(rid, created, data):
    source=str(data.get('type') or '')
    framework=data.get('suite') or data.get('framework')
    if framework not in LABELS:
        framework=next((key for prefix,key in LEGACY if source.casefold().startswith(prefix)), 'uncategorized')
    metric=str(data.get('metric') or '')
    execution=str(data.get('execution') or '')
    if execution not in ENVIRONMENTS:
        execution=''
    checks=[case for case in data.get('checks',[]) if isinstance(case,dict)]
    passed=failed=controls=controls_failed=0
    scores=[]
    for case in checks:
        if case.get('status') in ('skipped','cancelled','unsupported'):
            continue
        negative=(case.get('expected_pass') is False or
                  (framework=='promptfoo-offline' and case.get('assertion_passed') is False
                   and case.get('passed') is True))
        if negative:
            controls+=1
            if case.get('status') in ('execution_error','provider_error') or case.get('passed') is True and case.get('expected_pass') is False:
                controls_failed+=1
            continue
        if case.get('passed') is True:
            passed+=1
        elif case.get('passed') is False or case.get('status') in ('execution_error','provider_error'):
            failed+=1
        if finite(case.get('score')) and metric and case.get('metric',metric)==metric:
            scores.append(case['score'])
    job=data.get('job_status')
    outcome=(job if job in ('running','queued','failed','cancelled','interrupted') else
             'failed' if failed or controls_failed else 'passed' if passed or controls else 'unknown')
    title=' — '.join(filter(None,(LABELS[framework],metric.replace('_',' ').title(),f'Report #{rid}')))
    cohort=hashlib.sha256(json.dumps([
        data.get('provider'), data.get('model'), data.get('framework_version'), data.get('embedding_model'),
        sorted((str(case.get('case_id') or case.get('name')),str(case.get('threshold')),str(case.get('expected_pass')))
               for case in checks)
    ]).encode()).hexdigest()
    return {'framework':framework,'metric':metric,'dataset':str(data.get('dataset') or ''),
            'execution':execution,'provider':str(data.get('provider') or ''),'model':str(data.get('model') or ''),
            'evaluation_mode':str(data.get('evaluation_mode') or ''),'execution_id':str(data.get('execution_id') or ''),
            'created':str(created),'outcome':outcome,'duration':data['duration_ms'] if finite(data.get('duration_ms')) else None,
            'passed':passed,'failed':failed,'controls':controls,'controls_failed':controls_failed,'score':mean(scores) if scores else None,
            'title':title,'cohort':cohort,'search':' '.join((title,source,metric,str(data.get('dataset') or ''),str(data.get('model') or ''),
                                            str(data.get('execution_id') or ''))).casefold()}


def index_report(m,c,rid,created,report):
    data=presentation(json.loads(report),(m.SECRET,))
    values=summary(rid,created,data)
    columns=','.join(FIELDS)
    placeholders=','.join(':'+field for field in FIELDS)
    updates=','.join(f'{field}=excluded.{field}' for field in FIELDS)
    m.run(c,f'INSERT INTO qa_report_index(rid,{columns}) VALUES(:rid,{placeholders}) '
          f'ON CONFLICT(rid) DO UPDATE SET {updates}',rid=rid,**values)


def synchronize(m,c):
    # Workers publish to qa only. The web service indexes missing rows with its own database role.
    missing=m.rows(c,'SELECT q.id,q.created,q.results FROM qa q LEFT JOIN qa_report_index i ON i.rid=q.id '
                   "WHERE i.rid IS NULL OR (i.outcome IN ('running','queued') AND EXISTS "
                   "(SELECT 1 FROM qa_jobs j WHERE j.run_id=q.id AND j.status='interrupted')) "
                   'ORDER BY q.id LIMIT 1000')
    for row in missing:
        index_report(m,c,row['id'],row['created'],row['results'])


def presentation(data, extra_secrets=()):
    # Keep original stored evidence intact. Apply credential redaction at the read boundary.
    secret_names=('JWT_SECRET','ADMIN_PASSWORD','GROQ_API_KEY','GEMINI_API_KEY','BREVO_API_KEY',
                  'RESEND_API_KEY','SMTP_PASSWORD','DATABASE_URL','SHOPORA_EVAL_DISPATCH_TOKEN')
    secrets=tuple(value for value in (*extra_secrets,*(os.getenv(key) for key in secret_names)) if value)
    token=re.compile(r'\b(?:gsk_[A-Za-z0-9]{30,}|AIza[A-Za-z0-9_-]{35}|gh[pousr]_[A-Za-z0-9]{28,}|github_pat_[A-Za-z0-9_]{30,}|xkeysib-[A-Za-z0-9-]{30,})\b')
    def clean(value):
        if isinstance(value,str):
            for secret in secrets:
                value=value.replace(secret,'[REDACTED]')
            return token.sub('[REDACTED]',value)
        if isinstance(value,list):
            return [clean(item) for item in value]
        if isinstance(value,dict):
            return {key:clean(item) for key,item in value.items()}
        return value
    return clean(data)


def filename(report,rid,fmt):
    labels=summary(rid,'',presentation(report))
    name='_'.join(x for x in (labels['framework'],labels['metric']) if x)
    return f"{re.sub(r'[^a-z0-9_-]+','_',name.lower())[:100]}_report_{rid}.{fmt}"


class Annotation(BaseModel):
    name: str = Field(default='',max_length=100)
    tags: list[str] = Field(default_factory=list,max_length=8)
    favorite: bool = False
    archived: bool = False


class Selection(BaseModel):
    ids: list[int] = Field(min_length=1,max_length=8)


class Bulk(Selection):
    format: Literal['pdf','csv','xlsx','json']='json'


def install(m):
    with m.db() as c:
        m.run(c,"""CREATE TABLE IF NOT EXISTS qa_report_index(
              rid INTEGER PRIMARY KEY REFERENCES qa(id) ON DELETE CASCADE,framework TEXT NOT NULL,metric TEXT NOT NULL,
              dataset TEXT NOT NULL,execution TEXT NOT NULL,provider TEXT NOT NULL,model TEXT NOT NULL,
              evaluation_mode TEXT NOT NULL,execution_id TEXT NOT NULL,created TEXT NOT NULL,outcome TEXT NOT NULL,
              duration DOUBLE PRECISION,passed INTEGER NOT NULL,failed INTEGER NOT NULL,controls INTEGER NOT NULL,
              controls_failed INTEGER NOT NULL,score DOUBLE PRECISION,title TEXT NOT NULL,search TEXT NOT NULL,cohort TEXT NOT NULL)""")
        m.run(c,'CREATE INDEX IF NOT EXISTS qa_report_framework_created ON qa_report_index(framework,created,rid)')
        m.run(c,'CREATE INDEX IF NOT EXISTS qa_report_created ON qa_report_index(created,rid)')
        m.run(c,"""CREATE TABLE IF NOT EXISTS qa_report_annotations(
              uid INTEGER NOT NULL REFERENCES users(id),rid INTEGER NOT NULL REFERENCES qa(id) ON DELETE CASCADE,
              name TEXT NOT NULL,tags TEXT NOT NULL,favorite INTEGER NOT NULL,archived INTEGER NOT NULL,
              PRIMARY KEY(uid,rid))""")
        synchronize(m,c)

    def report_rows(c, uid, ids, *, limit_source=False):
        keys={f'id{i}':v for i,v in enumerate(ids)}
        if len(set(ids))!=len(ids) or any(i<1 for i in ids):
            raise HTTPException(422,'Choose distinct valid reports')
        if limit_source:
            length='octet_length(results)' if m.POSTGRES else 'length(CAST(results AS BLOB))'
            source=m.rows(c,f"SELECT sum({length}) AS bytes FROM qa "
                           f"WHERE id IN ({','.join(':'+key for key in keys)})",**keys)[0]['bytes']
            if source and source>4*1024*1024:
                raise HTTPException(413,'Selected source reports exceed 4 MiB')
        found=m.rows(c,'SELECT q.id,q.created,q.results,coalesce(a.name,\'\') AS custom_name, '
                     "coalesce(a.tags,'[]') AS tags,coalesce(a.favorite,0) AS favorite,coalesce(a.archived,0) AS archived "
                     'FROM qa q LEFT JOIN qa_report_annotations a ON a.rid=q.id AND a.uid=:uid '
                     f"WHERE q.id IN ({','.join(':'+key for key in keys)})",uid=uid,**keys)
        if len(found)!=len(ids):
            raise HTTPException(404,'Report not found')
        by_id={row['id']:row for row in found}
        return [by_id[id] for id in ids]

    def filtered(query,fields,uid,archived,favorite):
        params={'uid':uid,'archived':int(archived)}
        conditions=['coalesce(a.archived,0)=:archived']
        if favorite:
            conditions.append('coalesce(a.favorite,0)=1')
        for key,value in fields.items():
            if value:
                params[key]=value
                conditions.append(f'i.{key}=:{key}')
        if query:
            params['query']=query.strip().casefold().replace('!','!!').replace('%','!%').replace('_','!_')
            params['query']='%'+params['query']+'%'
            conditions.append("(i.search LIKE :query ESCAPE '!' OR lower(coalesce(a.name,'') || ' ' || coalesce(a.tags,'')) LIKE :query ESCAPE '!')")
        source=' FROM qa_report_index i LEFT JOIN qa_report_annotations a ON a.rid=i.rid AND a.uid=:uid'
        return source,conditions,params

    @m.app.get('/api/admin/report-center')
    def listing(q:str=Query('',max_length=160),framework:str=Query('',max_length=40),
                metric:str=Query('',max_length=70),dataset:str=Query('',max_length=80),
                execution:str=Query('',max_length=30),provider:str=Query('',max_length=40),
                evaluation_mode:str=Query('',max_length=60),model:str=Query('',max_length=100),outcome:str=Query('',max_length=30),
                start:date|None=None,end:date|None=None,favorite:bool=False,archived:bool=False,
                page:int=Query(1,ge=1,le=10000),limit:int=Query(10,ge=1,le=25),
                sort:Literal['newest','oldest','id','title','framework','metric','dataset','execution','model','passed','status','duration','score']='newest',
                u=Depends(m.admin)):
        fields=dict(framework=framework,metric=metric,dataset=dataset,execution=execution,
                    provider=provider,model=model,outcome=outcome,evaluation_mode=evaluation_mode)
        source,conditions,params=filtered(q,fields,u['id'],archived,favorite)
        if start and end and start>end:
            raise HTTPException(422,'Start date must precede end date')
        for key,value,cmp in [('start',start,'>='),('end',end,'<=')]:
            if value:
                params[key]=value.isoformat()
                conditions.append(f'substr(i.created,1,10){cmp}:{key}')
        where=' WHERE '+' AND '.join(conditions)
        order={
            'newest':'i.created DESC','oldest':'i.created ASC','id':'i.rid DESC',
            'title':"lower(coalesce(nullif(a.name,''),i.title)) ASC",'framework':'i.framework ASC',
            'metric':'i.metric ASC','dataset':'i.dataset ASC','execution':'i.execution ASC',
            'model':'i.model ASC','passed':'i.passed DESC','status':'i.outcome ASC',
            'duration':'i.duration DESC','score':'i.score DESC',
        }[sort]
        with m.db() as c:
            synchronize(m,c)
            total=m.run(c,'SELECT count(*)'+source+where,**params).scalar_one()
            last=max(1,(total+limit-1)//limit)
            page=min(page,last)
            reports=m.rows(c,"SELECT i.*,coalesce(a.name,'') AS custom_name,coalesce(a.tags,'[]') AS tags,"
                           'coalesce(a.favorite,0) AS favorite,coalesce(a.archived,0) AS archived,'
                           'coalesce((SELECT state FROM evaluation_jobs e WHERE e.run_id=i.rid LIMIT 1),'
                           '(SELECT status FROM qa_jobs d WHERE d.run_id=i.rid LIMIT 1)) AS execution_status'+source+where+
                           f' ORDER BY {order} NULLS LAST,i.rid DESC LIMIT :limit OFFSET :offset',
                           **params,limit=limit,offset=(page-1)*limit)
            folder_where=' WHERE '+' AND '.join(conditions[:1])
            folders=m.rows(c,'SELECT i.framework,i.metric,count(*) AS total'+source+folder_where+
                           ' GROUP BY i.framework,i.metric ORDER BY i.framework,i.metric',**params)
            facets={}
            for field in ('metric','dataset','execution','provider','model','outcome','evaluation_mode'):
                facets[field]=[row[field] for row in m.rows(c,f"SELECT DISTINCT {field} FROM qa_report_index "
                                                         f"WHERE {field}<>'' ORDER BY {field} LIMIT 100")]
            global_counts=m.rows(c,'SELECT outcome,execution,count(*) AS count,sum(passed) AS passed,sum(failed) AS failed '
                                'FROM qa_report_index GROUP BY outcome,execution')
            latest=m.run(c,'SELECT max(created) FROM qa_report_index').scalar_one()
            jobs=m.rows(c,"SELECT state,count(*) AS count FROM (SELECT CASE WHEN state='queued' AND attempts>0 THEN 'retry_pending' ELSE state END AS state FROM evaluation_jobs "
                       "UNION ALL SELECT status FROM qa_jobs) AS executions GROUP BY state")
            timeline=m.rows(c,'SELECT substr(i.created,1,10) AS day,count(*) AS count,avg(i.duration) AS duration,'
                           'sum(i.passed) AS passed,sum(i.failed) AS failed'+source+where+
                           ' GROUP BY substr(i.created,1,10) ORDER BY day DESC LIMIT 30',**params)
            distribution=m.rows(c,'SELECT i.framework,i.execution,count(*) AS count'+source+where+
                               ' GROUP BY i.framework,i.execution',**params)
            cloud=m.rows(c,"SELECT state,count(*) AS count,sum(CASE WHEN attempts>1 THEN 1 ELSE 0 END) AS retries,"
                          "avg(CASE WHEN started>=created THEN started-created ELSE NULL END) AS queue_seconds "
                          "FROM evaluation_jobs GROUP BY state")
            trend=[]
            if framework and metric and dataset and model and evaluation_mode and execution:
                cohort=m.run(c,'SELECT i.cohort'+source+where+
                             ' AND i.score IS NOT NULL ORDER BY i.created DESC,i.rid DESC LIMIT 1',**params).scalar_one_or_none()
                if cohort:
                    trend=m.rows(c,'SELECT i.rid,i.created,i.score,i.duration'+source+where+
                                 ' AND i.score IS NOT NULL AND i.cohort=:cohort ORDER BY i.created DESC LIMIT 30',
                                 cohort=cohort,**params)
        for report in reports:
            report['tags']=json.loads(report['tags'])
        return {'reports':reports,'total':total,'page':page,'last':last,'folders':folders,'labels':LABELS,'facets':facets,
                'counts':global_counts,'latest':latest,'jobs':jobs,'analytics':{'timeline':timeline[::-1],
                'distribution':distribution,'cloud':cloud,'trend':trend[::-1]}}

    @m.app.get('/api/admin/report-center/{rid}')
    def detail(rid:int,u=Depends(m.admin)):
        with m.db() as c:
            row=report_rows(c,u['id'],[rid])[0]
            jobs=m.rows(c,'SELECT id,state,started,finished,attempts,heartbeat,execution_id,error '
                       'FROM evaluation_jobs WHERE run_id=:id',id=rid)
        data=presentation(json.loads(row.pop('results')),(m.SECRET,))
        return {**row,'tags':json.loads(row['tags']),'summary':summary(rid,row['created'],data),
                'report':data,'job':presentation(jobs[0],(m.SECRET,)) if jobs else None}

    @m.app.put('/api/admin/report-center/{rid}')
    def annotate(rid:int,data:Annotation,u=Depends(m.admin)):
        tags=list(dict.fromkeys(tag.strip() for tag in data.tags if tag.strip()))
        if any(len(tag)>32 or any(ord(char)<32 for char in tag) for tag in tags):
            raise HTTPException(422,'Each tag must be at most 32 printable characters')
        with m.db() as c:
            if not m.rows(c,'SELECT id FROM qa WHERE id=:id',id=rid):
                raise HTTPException(404,'Report not found')
            m.run(c,'INSERT INTO qa_report_annotations VALUES(:uid,:rid,:name,:tags,:favorite,:archived) '
                  'ON CONFLICT(uid,rid) DO UPDATE SET name=excluded.name,tags=excluded.tags,'
                  'favorite=excluded.favorite,archived=excluded.archived',uid=u['id'],rid=rid,
                  name=data.name.strip(),tags=json.dumps(tags),favorite=int(data.favorite),archived=int(data.archived))
        return {'saved':True}

    @m.app.post('/api/admin/report-center/compare')
    def compare(data:Selection,u=Depends(m.admin)):
        if not 2<=len(data.ids)<=4:
            raise HTTPException(422,'Select two to four reports')
        with m.db() as c:
            rows=report_rows(c,u['id'],data.ids)
        reports=[]
        configurations=[]
        for row in sorted(rows,key=lambda r:(r['created'],r['id'])):
            original=presentation(json.loads(row['results']),(m.SECRET,))
            sums=summary(row['id'],row['created'],original)
            checks=original['checks']
            configs=(sums['framework'],sums['metric'],sums['dataset'],sums['provider'],sums['model'],
                     sums['evaluation_mode'],sums['execution'],original.get('embedding_model'),original.get('framework_version'),
                     tuple(sorted((str(x.get('case_id') or x.get('name')),str(x.get('threshold')),str(x.get('expected_pass')))
                                  for x in checks)))
            configurations.append(configs)
            reports.append({'id':row['id'],**sums,'custom_name':row['custom_name'],
                            'checks':[{k:x.get(k) for k in ('name','case_id','score','threshold','passed','expected_pass','reason')}
                                      for x in checks]})
        compatible=(all(item==configurations[0] for item in configurations)
                    and configurations[0][0]!='uncategorized'
                    and bool(configurations[0][2])
                    and bool(configurations[0][-1]))
        # A failing metric score remains comparable when every case produced a real metric value.
        scored=compatible and all(item['score'] is not None and all(
            case['expected_pass'] is False or finite(case['score']) for case in item['checks']) for item in reports)
        first,last=reports[0],reports[-1]
        return {'reports':reports,'compatible':compatible,
                'score_difference':last['score']-first['score'] if scored else None,
                'duration_difference':last['duration']-first['duration'] if compatible and
                first['duration'] is not None and last['duration'] is not None else None}

    @m.app.post('/api/admin/report-center/bulk')
    def bulk(data:Bulk,u=Depends(m.admin)):
        with m.db() as c:
            rows=report_rows(c,u['id'],data.ids,limit_source=True)
        if sum(len(row['results'].encode()) for row in rows)>4*1024*1024:
            raise HTTPException(413,'Selected source reports exceed 4 MiB')
        packed=io.BytesIO()
        with ZipFile(packed,'w') as archive:
            for row in rows:
                content,_=m.build_qa_export(row['id'],row['created'],json.loads(row['results']),data.format)
                if packed.tell()+content.getbuffer().nbytes>8*1024*1024:
                    raise HTTPException(413,'Selected exports exceed 8 MiB')
                archive.writestr(filename(json.loads(row['results']),row['id'],data.format),content.getbuffer())
        if packed.tell()>8*1024*1024:
            raise HTTPException(413,'Selected exports exceed 8 MiB')
        return Response(packed.getvalue(),media_type='application/zip',headers={'Cache-Control':'private, no-store',
                        'Content-Disposition':'attachment; filename="shopora-evaluation-reports.zip"'})
