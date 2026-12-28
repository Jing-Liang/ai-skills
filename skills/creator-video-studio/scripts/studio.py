"""Local media helper. Python 3.9+. All outputs belong in a separate project."""
import argparse,json,subprocess as sp,shutil,os,sys,re,time,hashlib,tempfile
from pathlib import Path
start=time.monotonic()
def tool(name):
    loc=shutil.which(name)
    if not loc and name=='ffmpeg':
        try:
            import imageio_ffmpeg; loc=imageio_ffmpeg.get_ffmpeg_exe()
        except Exception: pass
    return loc
def call(name,*args):
    if not tool(name):raise ValueError('Missing '+name)
    r=sp.run([tool(name),*map(str,args)],stdout=sp.PIPE,stderr=sp.PIPE,text=True,errors='replace',stdin=sp.DEVNULL)
    if r.returncode:raise ValueError(r.stderr[-450:])
    return r
def put(p,s):
    with open(p,'x',encoding='utf8') as f:f.write(s)
def save(p,x):put(p,json.dumps(x,ensure_ascii=False,indent=2))
def probe(p):
    v=json.loads(call('ffprobe','-v','error','-show_entries','format=duration,format_name:stream=index,codec_type,codec_name,width,height,avg_frame_rate,r_frame_rate,color_range,color_space,color_transfer,color_primaries,sample_rate,channels,duration,start_time','-of','json',p).stdout)
    if tool('exiftool'):
        e=json.loads(call('exiftool','-api','LargeFileSupport=1','-j','-Encoder','-Model','-FirmwareVersion','-DjiCameraColorGammaSxS',p).stdout)[0]
        e.pop('SourceFile',None);v['camera']=e
    v['grade']='manual review';return v
def scan(a):
    root=Path(a.input).resolve(strict=True);out=Path(a.output).resolve()
    if root.is_dir() and (root==out or root in out.parents):raise ValueError('Keep output outside media folder')
    cache=out/'cache';cache.mkdir(exist_ok=True,parents=True)
    data=[];hits=0
    ext='mp4 mov mkv avi m4v mxf mts m2ts webm wav flac mp3 aac m4a jpg jpeg png heic webp cube'.split()
    for p in ([root] if root.is_file() else sorted(root.rglob('*'))):
        if p.is_symlink() or not p.is_file():continue
        k=p.suffix.lower()[1:]
        if root!=p and k not in ext:continue
        row={'file':str(p.relative_to(root.parent if root.is_file() else root)),'rights':'unknown','status':'unreviewed'}
        try:
            st=p.stat();key=hashlib.sha256(str((str(p),st.st_size,st.st_mtime_ns,tool('exiftool'),1)).encode()).hexdigest()
            q=cache/(key+'.json')
            if q.exists():v=json.loads(q.read_text());hits+=1
            else:
                v=probe(p) if k!='cube' else {'type':'LUT','conversion':'unconfirmed'}
                save(q,v)
            row.update(v)
        except Exception as e:row['error']=str(e)
        data.append(row)
    report=out/('index-'+str(time.time_ns())+'.json');save(report,data)
    errors=sum('error' in x for x in data);print(report,len(data),'files',hits,'cached',errors,'errors')
    if errors or not data:sys.exit(2)
def qc(a):
    p=Path(a.input).resolve(strict=True);v=probe(p);streams=v['streams']
    av=any(s['codec_type']=='audio' for s in streams);vid=any(s['codec_type']=='video' for s in streams)
    args=['-hide_banner','-nostats','-xerror','-i',p]
    if av:args+=['-map','0:a:0','-af','silencedetect=n=-50dB:d=0.75,ebur128=peak=true:framelog=verbose']
    if vid:args+=['-map','0:v:0','-vf','blackdetect=d=0.15:pix_th=0.10,freezedetect=n=-55dB:d=1.0']
    log=call('ffmpeg',*args,'-f','null','-').stderr
    v['events']=[x.split('] ',1)[-1] for x in log.splitlines() if re.search('black_start:|silence_(start|end):|freeze_(start|end):',x)]
    if av:
        l=log.split('Summary:')[-1]
        for key,pat in [('LUFS',r'I:\s+([-\d.inf]+) LUFS'),('dBTP',r'Peak:\s+([-\d.inf]+) dBFS')]:
            m=re.search(pat,l);v[key]=m[1] if m else 'unknown'
    v['scope']='First video/audio streams. Candidates only. Human review required.'
    save(a.output,v);print(v.get('LUFS'),v.get('dBTP'),len(v['events']),'events')
def subs(a):
    rows=json.loads(Path(a.input).read_text(encoding='utf8'));end=0;srt='';ass=''
    if not rows:raise ValueError('Empty captions')
    def ts(x,ass=False):
        n=round(x/10) if ass else x;d=100 if ass else 1000
        return f'{n//(3600*d):02}:{n//(60*d)%60:02}:{n//d%60:02}'+(f'.{n%d:02}' if ass else f',{n%d:03}')
    for i,row in enumerate(rows,1):
        s,e,c,b=[row[k] for k in ['in_ms','out_ms','zh','en']];word=row.get('focus','')
        if not (type(s)==type(e)==int and end<=s<e and e-s>=10 and c.strip() and b.strip() and word in c and not any(t in c+b for t in ['{','}','\\','\r','\n'])):raise ValueError(f'check cue {i}')
        end=e;srt+=f'{i}\n{ts(s)} --> {ts(e)}\n{c}\n{b}\n\n'
        if word:c=c.replace(word,r'{\c&H52DAFF&}'+word+r'{\rZH}',1)
        for style,txt in [('ZH',c),('EN',b)]:ass+=f'Dialogue: 0,{ts(s,True)},{ts(e,True)},{style},,0,0,0,,{txt}\n'
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
    base=(Path(__file__).resolve().parents[1]/'assets/base.ass').read_text()
    put(out/'captions.srt',srt);put(out/'captions.ass',base+ass)
def demo(a):
    with tempfile.TemporaryDirectory() as d:
        old=os.getcwd();dest=Path(a.output).resolve()
        a.input=Path(__file__).resolve().parents[1]/'assets/cues.json';a.output=Path(d)/'sub';subs(a)
        try:
            os.chdir(a.output)
            call('ffmpeg','-v','error','-n','-f','lavfi','-i','color=c=0x122633:s=1280x720:r=30:d=6','-vf','ass=captions.ass','-an','-c:v','libx264','-pix_fmt','yuv420p',dest)
        finally:os.chdir(old)
p=argparse.ArgumentParser();g=p.add_subparsers(dest='op',required=True)
for k in ['scan','qc','subs','demo','doctor']:
    u=g.add_parser(k)
    if k not in ['demo','doctor']:u.add_argument('input')
    if k!='doctor':u.add_argument('output')
a=p.parse_args()
if a.op=='doctor':print({k:tool(k) for k in ['ffmpeg','ffprobe','exiftool','node']})
else:globals()[a.op](a)
print(round(time.monotonic()-start,3),'s')
