import json,os,subprocess as sp,time,datetime as dt,re,concurrent.futures as cf
from pathlib import Path
home=Path.home()
os.environ['PATH']=str(home/'.local/bin')+':/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin'
def query(name):
    if name!='codex':
        r=sp.run([name,'usage','--json'],capture_output=True,timeout=23,text=True)
        if r.returncode:
            raise ValueError('请登录 '+name+' CLI' if re.search('not signed in|login|unauthenticated',r.stderr,re.I) else '查询失败，检查网络或登录状态')
        return json.loads(r.stdout)
    p=sp.Popen(['codex','app-server'],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,text=True)
    def send(**kw):
        p.stdin.write(json.dumps(kw)+'\n');p.stdin.flush()
    import threading
    t=threading.Timer(23,p.kill);t.start()
    try:
        send(id=1,method='initialize',params={'clientInfo':{'name':'quota_board','version':'1.0','title':'Quota'}})
        for line in p.stdout:
            a=json.loads(line)
            if a.get('id')==1:
                send(method='initialized',params={})
                send(id=2,method='account/rateLimits/read',params=None)
            if a.get('id')==2:
                return a['result']['rateLimits']
        raise TimeoutError()
    finally:
        t.cancel()
        p.kill();p.wait()
def stamp(x):
    if not x:return None
    if isinstance(x,dict):x=x.get('seconds')
    try:
        n=float(x)
        return n/1000 if n>1e11 else n
    except:
        try:return dt.datetime.fromisoformat(re.sub(r'\.\d+','',x).replace('Z','+00:00')).timestamp()
        except:return None
def decode(data):
    rows=[]
    def walk(d,label='',end=None):
        if isinstance(d,list):
            for i,v in enumerate(d):walk(v,label or str(i+1),end)
        if not isinstance(d,dict):return
        m={k.lower().replace('_',''):v for k,v in d.items()}
        def get(*keys):return next((m[k] for k in keys if m.get(k)!=None),None)
        end=stamp(get('resetsat','resetat','resettime','quotaresettime','resetatms','resettimeunix','endtime','reset')) or end
        if not end and get('resetinseconds')!=None:end=time.time()+float(get('resetinseconds'))
        title=get('displayname','label','name','quotabucketname','modelname','model','title','window','period')
        if isinstance(title,str):
            short={'Weekly Limit Remaining':'每周','Five Hour Limit Remaining':'5 小时'}.get(title,title)
            if short!=title:
                group=label if label and label.lower() not in ('quota','quotas','quotasummary','buckets','quotabuckets','limits','usage','groups','models','quotagroups') else ''
                label=(group+' · ' if group else '')+short
            else:label=short
        label={300:'5 小时',10080:'每周',1440:'每日'}.get(get('windowdurationmins','windowminutes','windowdurationminutes'),label)
        for k,scale,base in [('remainingfraction',100,0),('remainingpercentage',1,0),('remainingpercent',1,0),('percentremaining',1,0),('usedpercent',-1,100),('usedpercentage',-1,100),('percentused',-1,100),('usagepercent',-1,100),('usagepercentage',-1,100),('usedfraction',-100,100)]:
            if get(k)!=None:
                v=base+scale*float(str(m[k]).rstrip('%'))
                if 0<=v<=100:
                    rows.append(dict(label=label or '套餐',left=round(v,2),end=end))
                break
        for k,v in d.items():
            if isinstance(v,(dict,list)):
                walk(v,{'primary':'短周期','secondary':'长周期','weekly':'每周','daily':'每日','session':'会话'}.get(k,label or k),end)
    walk(data)
    seen={}
    for row in rows:
        key=row['label']
        seen[key]=seen.get(key,0)+1
        if seen[key]>1:row['label']=key+' · 第'+str(seen[key])+'组'
    return sorted(rows,key=lambda r:('每周' not in r['label'] and 'week' not in r['label'].lower(),r['end'] or 1e15))
def fetch(name):
    try:
        data=query(name)
        rows=decode(data)
        if name=='grok':
            plan=data.get('plan') if isinstance(data,dict) else None
            for r in rows:
                if r['label'].lower()=='weekly':r['label']='每周'+(f' · {plan}' if isinstance(plan,str) and plan else '')
                elif r['label']=='套餐':r['label']='Grok CLI 套餐'
        if rows:return dict(rows=rows,at=time.time(),note='')
        return dict(note='未识别字段 '+','.join(list(data)[:4])[:80] if isinstance(data,dict) else '未识别用量格式')
    except (TimeoutError,sp.TimeoutExpired):return dict(note='查询超时')
    except ValueError as e:return dict(note=str(e) if str(e).startswith(('请登录','查询失败')) else '数据格式待适配')
    except Exception as e:return dict(note='查询不可用 · '+type(e).__name__)
if __name__=='__main__':
    with cf.ThreadPoolExecutor(3) as pool:print(json.dumps(list(pool.map(fetch,['codex','agy','grok'])),ensure_ascii=False))
