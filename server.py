from engine import *
from adapter import observe
from presentation import present
from gamepad import segments,sequence,DIRECTIONS
from player import terrain,route
import time,threading,json,sys,io,secrets
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
os.chdir(ROOT)
port=int(os.getenv('GBA_PORT','8769'))
host=f'127.0.0.1:{port}'
lock=threading.RLock()
speed=float(os.getenv('GBA_SPEED','1'))
owner='agent'
realtime=False

def idle_frames():
    # Keep the emulator serialized with commands. Never replay missed ticks.
    deadline=time.perf_counter()
    while True:
        with lock:
            active=realtime and not paused and owner=='agent'
            if active:
                e.step()
        now=time.perf_counter()
        deadline=max(now,deadline+1/60) if active else now+.05
        time.sleep(deadline-now)
interrupt=threading.Event()
def restore(path):
    # Render a preview on the local core, then roll back the frame and sound.
    e.load(path)
    e.step()
    preview=e.image
    e.load(path)
    e.image=preview

def record(a,s):
    with (folder/'events.jsonl').open('a',encoding='utf8') as f:
        print(json.dumps(dict(time=time.time(),action=a,state=s),ensure_ascii=False),file=f)

def state():
    s=observe(e)
    if s.get('scene') in ('field','dialogue','choice') and 'map' in s:
        point=(s['map'],s['x'],s['y'])
        if point not in seen:
            seen.add(point)
            with (folder/'map.jsonl').open('a') as f:print(json.dumps(point),file=f)
    return s
def action(a):
    global paused,owner,speed
    op=a.get('op','observe')
    with lock:
        if op in ('takeover','release','speed'):
            if a.get('source')!='human':raise ValueError('需要观战端操作')
            if op=='speed':
                if a.get('value') not in (0,1,2,4):raise ValueError('speed')
                speed=a['value']
            else:
                owner='human' if op=='takeover' else 'agent'
                interrupt.clear()
            return dict(owner=owner,speed=speed)
        if op in ('press','timeline','walk','load','resume') and a.get('source','agent')!=owner:
            raise ValueError('控制权属于 '+owner)
        if op=='pause':paused=True
        elif op=='resume':paused=False
        elif op=='inspect':
            return state()|dict(paused=paused)
        elif op=='sequence':
            buttons=sequence(a.get('buttons'))
            before=state()
            if paused or owner!=a.get('source','agent'):raise ValueError('暂停或没有控制权')
            done=0
            reason='complete'
            for k in buttons:
                if interrupt.is_set() or paused:
                    reason='interrupted'
                    break
                if before.get('scene') in ('choice','dialogue') and set(k.split()) & {'A','B','START'}:
                    reason='decision'
                    break
                moving=before.get('scene')=='field' and bool(set(k.split()) & DIRECTIONS)
                after=action(dict(op='press',source=a.get('source','agent'),key='' if k=='WAIT' else k,
                                  frames=11 if moving else 5,rest=19 if moving else 25))
                done+=1
                if paused or interrupt.is_set():reason='interrupted'
                elif any(before.get(j)!=after.get(j) for j in ('scene','map','last_text')):reason='event'
                elif after.get('battle',{}).get('phase')!=before.get('battle',{}).get('phase'):reason='event'
                elif moving and (before.get('x'),before.get('y'))==(after.get('x'),after.get('y')):reason='blocked'
                before=after
                if reason!='complete':break
            return dict(state=before,done=done,stop=reason)
        elif op=='atlas':
            from atlas import atlas
            s=state()
            return atlas(folder,s.get('map'),a.get('target'),(s.get('x'),s.get('y')))
        elif op=='memory':
            from adventure import recall
            return recall(folder,a.get('category'),a.get('note'))
        elif op in ('look','plan','walk'):
            s=state()
            grid=terrain(e,s)
            if op=='look':return dict(state=s,grid=grid)
            target=(int(a['x']),int(a['y']))
            path=route(s,grid,target)
            if op=='plan':return dict(path=path,grid=grid)
            if s['scene']!='field':raise ValueError('请先结束对话')
            done=[]
            for k in path[:12]:
                if paused or interrupt.is_set():break
                dx,dy={'LEFT':(-1,0),'RIGHT':(1,0),'UP':(0,-1),'DOWN':(0,1)}[k]
                before=s
                s=action(dict(op='press',key=k,source=a.get('source','agent'),frames=11,rest=18))
                done.append(k)
                if s.get('scene')!='field' or s.get('map')!=before['map'] or (s.get('x'),s.get('y'))!=(before['x']+dx,before['y']+dy):break
                if s.get('last_text')!=before.get('last_text'):break
            return dict(state=s,attempted=done,reached=s.get('map')==before['map'] and (s.get('x'),s.get('y'))==target if done else not path)
        elif op in ('press','timeline'):
            if paused:raise ValueError('paused')
            steps=segments(a)
            prior=observe(e).get('last_text')
            elapsed=0
            for key,duration in steps:
                for _ in range(duration):
                    if paused or interrupt.is_set():break
                    start=time.monotonic()
                    e.step(key)
                    elapsed+=1
                    if elapsed%8==1:state()
                    if speed:time.sleep(max(0,1/(60*speed)-(time.monotonic()-start)))
                if paused or interrupt.is_set():break
            e.save(folder/'auto.state')
        elif op=='screenshot':
            if a.get('inline'):
                import base64
                if e.image is None:raise ValueError('暂无画面')
                buf=io.BytesIO()
                e.image.save(buf,'PNG')
                return dict(type='image',mimeType='image/png',data=base64.b64encode(buf.getvalue()).decode('ascii'))
            p=folder/f'frame-{e.frame}.png'
            if e.image is None:raise ValueError('advance one frame first')
            e.image.save(p)
            return dict(path=str(p))
        elif op=='journal':
            p=folder/'journal.md'
            if a.get('note'):
                with p.open('a',encoding='utf8') as f:print(f"- [{e.frame}] {a['note']}",file=f)
            return dict(notes=p.read_text('utf8')[-3000:] if p.exists() else '')
        elif op=='map':return dict(visited=sorted(seen))
        elif op in ('save','load'):
            slot=int(a.get('slot',1))
            if not 1<=slot<=99:raise ValueError('slot')
            p=folder/f'{slot}.state'
            if op=='save':
                if p.exists():raise ValueError('slot occupied')
                e.save(p)
            else:
                e.save(folder/'before-load.state')
                restore(p)
                e.save(folder/'auto.state')
        elif op not in ('observe','pause','resume'):raise ValueError('unknown action')
        s=state()|dict(paused=paused)
        if op!='observe':
            record(a,s)
            history.append(dict(action=a,state=s))
            del history[:-12]
        if op in ('press','timeline') and s.get('scene')=='field' and s.get('last_text') and s['last_text']!=prior:
            s=dict(s,new_text=s['last_text'])
        if op=='timeline':
            return dict(state=s,elapsed=elapsed,stop='complete' if elapsed==sum(n for _,n in steps) else 'interrupted')
        return s
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,b,kind='application/json',status=200):
        if not isinstance(b,bytes):b=json.dumps(b,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def valid(self):
        return self.headers.get('Host')==host and self.headers.get('Origin','http://'+host)=='http://'+host
    def do_GET(self):
        if not self.valid():return self.send_error(403)
        if self.path=='/instance':return self.reply(dict(id=os.environ.get('GBA_INSTANCE')))
        if self.path=='/':return self.reply(Path('watch.html').read_bytes(),'text/html; charset=utf-8')
        if self.path=='/sound.js':return self.reply(Path('sound.js').read_bytes(),'text/javascript; charset=utf-8')
        if self.path=='/memory':
            from adventure import recall
            with lock:data=recall(folder)
            return self.reply(data)
        if self.path.startswith('/audio?after='):
            try:after=int(self.path.split('=',1)[1])
            except ValueError:return self.send_error(400)
            with e.audio_lock:
                end=e.audio_id
                data=b''.join(chunk for seq,chunk in e.audio if seq>after)
            return self.reply(end.to_bytes(8,'little')+data,'application/octet-stream')
        if self.path=='/frame':
            buf=io.BytesIO()
            if e.image:e.image.save(buf,'PNG')
            return self.reply(buf.getvalue(),'image/png')
        if self.path=='/status':
            return self.reply(dict(frame=e.frame,realtime=realtime,paused=paused,events=history[:],visited=len(seen),profile=profile,speed=speed,owner=owner,audio=e.audio_id,rate=e.rate))
        self.send_error(404)
    def do_POST(self):
        global paused,realtime
        if not self.valid() or self.headers.get('X-GBA')!='local':return self.send_error(403)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<=16384:raise ValueError('size')
            a=json.loads(self.rfile.read(n))
            if a.get('op') in ('takeover','release') and a.get('source')=='human':interrupt.set()
            if a.get('op')=='pause':paused=True
            if a.get('op')=='realtime':
                if a.get('source')!='human' or type(a.get('value')) is not bool:
                    raise ValueError('invalid realtime setting')
                realtime=a['value']
                return self.reply(dict(realtime=realtime))
            if a.get('op')=='shutdown':
                with lock:
                    paused=True
                    e.save(folder/'auto.state')
                    self.reply(dict(stopped=True,frame=e.frame))
                server.shutdown()
                return
            result=action(a)
            self.reply(present(a.get('op','observe'),result))
        except Exception as err:self.reply(dict(error=str(err)),status=400)
if __name__=='__main__':
    if port==0:
        try:
            prior=int((ROOT/'data/port.txt').read_text('ascii'))
            if 1024<=prior<=65535:port=prior
        except (OSError,ValueError):pass
    try:server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    except OSError:
        if os.getenv('GBA_PORT')!='0':raise
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    port=server.server_port
    host=f'127.0.0.1:{port}'
    path=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT/'data/game.gba'
    e=Engine(path)
    profile=os.getenv('GBA_PROFILE','')
    folder=ROOT/'data'/e.sha
    if profile:
        if not profile.isalnum():raise ValueError('Invalid profile')
        folder=folder/'runs'/profile
    folder.mkdir(parents=True,exist_ok=True)
    p=folder/'map.jsonl'
    seen={tuple(json.loads(line)) for line in p.read_text().splitlines()} if p.exists() else set()
    history=[];paused=False
    e.step()
    if (folder/'auto.state').exists():restore(folder/'auto.state')
    else:e.step('',121)
    record(dict(op='boot',profile=profile),state())
    history.append(dict(action={'op':'boot'},state=state()))
    (ROOT/'data/port.txt').write_text(str(port),'ascii')
    threading.Thread(target=idle_frames,daemon=True).start()
    server.serve_forever()
    server.server_close()

