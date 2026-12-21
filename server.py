# Embedded Python may otherwise import engine from a different portable copy.
import sys
from pathlib import Path
if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine import *
from adapter import observe
from adventure import Adventure,Commentary
from presentation import present
from gamepad import segments,sequence,DIRECTIONS
from player import terrain,route
import time,threading,json,io,secrets
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
os.chdir(ROOT)
port=int(os.getenv('GBA_PORT','8769'))
host=f'127.0.0.1:{port}'
session_id=secrets.token_hex(12)
lock=threading.RLock()
speed=float(os.getenv('GBA_SPEED','1'))
speed_locked=(speed==0)
owner='agent'
realtime=False
live_state=None
book=None
human_pause=False

def idle_frames():
    # Keep the emulator serialized with commands. Never replay missed ticks.
    deadline=time.perf_counter()
    while True:
        with lock:
            active=realtime and not paused and owner=='agent'
            if active:
                e.step()
                state()
            elif live_state is not None and live_state.get('frame')!=e.frame:
                state()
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

def adventure():
    global book
    if book is None or book.folder!=folder:
        book=Adventure(folder)
    return book


def record(a,s):
    journal=adventure()
    with (folder/'events.jsonl').open('a',encoding='utf8') as f:
        print(json.dumps(dict(time=time.time(),action=a,state=s),ensure_ascii=False),file=f)
    journal.ingest(a,s)

def state():
    global live_state
    s=observe(e)
    # Only the emulator thread reads RAM. HTTP observers can read the
    # latest published snapshot without waiting for a long command.
    live_state=s
    if s.get('scene') in ('field','dialogue','choice') and 'map' in s:
        point=(s['map'],s['x'],s['y'])
        if point not in seen:
            seen.add(point)
            with (folder/'map.jsonl').open('a') as f:print(json.dumps(point),file=f)
    return s
def tick(key):
    start=time.monotonic()
    e.step(key)
    if speed:time.sleep(max(0,1/(60*speed)-(time.monotonic()-start)))

TEAM_OPS=('details','box_list','switch','use_item','give_item','take_item','reorder')

def action(a,*,stride=False):
    global paused,owner,speed,human_pause,speed_locked
    op=a.get('op','observe')
    if a.get('avoid_grass') and op not in ('walk','plan','approach','talk'):
        raise ValueError('avoid_grass is only available for local movement')
    with lock:
        if op in ('takeover','release','speed'):
            source=a.get('source','agent')
            if op=='speed':
                value=a.get('value')
                if source=='human' and value=='auto':
                    speed_locked=False
                    if speed==0:speed=1
                else:
                    if source=='agent':
                        if paused or owner!='agent' or interrupt.is_set():
                            raise ValueError('暂停或接管期间不能调速')
                        if speed_locked:raise ValueError('观众已固定速度，请等待观众恢复自动调速')
                    elif source!='human':raise ValueError('未知控制来源')
                    if type(value)!=int or value not in (1,2,4,10) and not (source=='human' and value==0):
                        raise ValueError('speed 1|2|4|10')
                    speed=value
                    speed_locked=source=='human'
            else:
                if source!='human':raise ValueError('需要观战端操作')
                owner='human' if op=='takeover' else 'agent'
                interrupt.clear()
            return dict(owner=owner,speed=speed,speed_locked=speed_locked)
        if op in ('press','timeline','walk','approach','navigate','load','talk','advance','select','type_name','set_clock','find_item',*TEAM_OPS) and a.get('source','agent')!=owner:
            raise ValueError('控制权属于 '+owner)
        if op=='pause':
            paused=True
            human_pause=human_pause or a.get('source')=='human'
        elif op=='resume':
            if a.get('source')!='human' and (human_pause or owner=='human'):
                raise ValueError('请等待观战端恢复运行')
            paused=human_pause=False
        elif op=='inspect':
            return state()|dict(paused=paused,owner=owner,realtime=realtime,speed=speed,speed_locked=speed_locked)
        elif op in ('talk','advance','type_name','set_clock','find_item',*TEAM_OPS):
            from dialogue import converse
            if paused:raise ValueError('paused')
            def step(key):
                tick(key)
                return state()
            def interrupted():
                return paused or interrupt.is_set()
            if op=='box_list':
                from storage import scan_box
                result=scan_box(state(),step,interrupted)
            elif op in TEAM_OPS:
                from team_actions import perform
                result=perform(state(),op,a.get('target'),a.get('member'),step,interrupted)
            elif op=='find_item':
                from inventory import find_item
                result=find_item(state(),a.get('target'),step,interrupted)
            elif op=='set_clock':
                from wall_clock import set_clock
                result=set_clock(state(),a.get('target'),step,interrupted)
            elif op=='type_name':
                from naming import type_name
                result=type_name(state(),a.get('target'),step,interrupted)
            else:
                initial=state()
                walked=0
                if op=='talk' and ('x' in a or 'y' in a):
                    target=(a.get('x'),a.get('y'))
                    if not all(type(v) is int for v in target):
                        raise ValueError('talk requires both x and y')
                    if initial.get('scene')!='field' or target not in terrain(e,initial)['actors']:
                        return dict(state=initial,stop='no_target',elapsed=0,turns=0,dialogue=[])
                    approach=action(dict(a,op='approach'))
                    initial=approach['state']
                    walked=len(approach['attempted'])
                    if not approach['reached']:
                        return dict(state=initial,stop=approach['stop'],steps=walked,
                                    elapsed=0,turns=0,dialogue=[])
                previous=history[-1] if history else {}
                resumed=(initial.get('scene')=='dialogue' and bool(previous.get('dialogue'))
                         and previous.get('state')==initial)
                result=converse(op,initial,step,interrupted,resumed=resumed)
                if walked:result['steps']=walked
            if result['elapsed']:
                e.save(folder/'auto.state')
                extra={'dialogue':result['dialogue']} if 'dialogue' in result else {}
                event=dict(action=a,state=result['state'],**extra)
                record(a|extra,result['state'])
                history.append(event)
                del history[:-12]
            return result
        elif op=='select':
            from menu_action import select_option
            if paused:raise ValueError('paused')
            initial=state()
            if (a.get('target')=='合上背包' and initial.get('scene')=='bag'
                    and initial.get('ready') and not initial.get('stable')):
                before=initial
                initial=action(dict(op='press',source=a.get('source','agent'),key='',frames=1,rest=0))
                if initial.get('scene')!='bag' or initial.get('bag_mode')!=before.get('bag_mode'):
                    return dict(state=initial,moves=0,stop='changed')
            if initial.get('scene') in ('terminal','storage_menu'):
                before=initial
                initial=action(dict(op='press',source=a.get('source','agent'),key='',frames=16,rest=0))
                if any(initial.get(k)!=before.get(k) for k in ('scene','options','cursor')):
                    return dict(state=initial,moves=0,stop='changed')
            if initial.get('battle',{}).get('phase') in ('指令','询问'):
                # The first frame with a command callback can still ignore A.
                before=initial
                initial=action(dict(op='press',source=a.get('source','agent'),key='',frames=12,rest=0))
                # Cursor and text may settle without changing the decision.
                fields=('phase','active','double','options','moves','prompt','player','opponent','slots')
                if initial.get('scene')!='battle' or any(
                        initial.get('battle',{}).get(k)!=before['battle'].get(k) for k in fields):
                    return dict(state=initial,moves=0,stop='changed')
            if initial.get('scene')=='choice' and initial.get('ready') is False:
                initial=action(dict(op='press',source=a.get('source','agent'),key='',frames=6,rest=0))
                if initial.get('scene')!='choice' or not initial.get('ready'):
                    return dict(state=initial,moves=0,stop='not_ready')
            def press_option(key):
                rest=40 if initial.get('prompt')=='角色' else 8
                if initial['scene'] in ('storage','box_destination','box_jump'):rest=18
                if initial['scene']=='storage' and initial.get('mode')=='整理精灵':
                    rest=90 if str(a.get('target')).startswith('盒子') else 20
                if initial['scene'] in ('battle','bag','bag_actions','shop_buy'):rest=16
                if key=='B' and initial['scene']=='bag':rest=90
                if key=='A':
                    rest=65 if initial['scene'] in ('menu','main_menu','party_actions') else 24
                    if initial['scene'] in ('battle','bag','bag_actions','shop_buy'):rest=40
                    if initial['scene']=='shop' and a.get('target')=='出售':rest=100
                    if initial.get('battle',{}).get('phase')=='询问' or initial.get('learning'):rest=100
                    if a.get('target')=='背包' and initial['scene'] in ('battle','menu'):rest=75
                    if initial['scene'] in ('storage_menu','box_actions','box_exit','box_destination','box_jump','box_header'):rest=130
                return action(dict(op='press',source=a.get('source','agent'),
                                   key=key,frames=1,rest=rest))
            result=select_option(initial,a.get('target'),press_option,
                                 lambda: paused or interrupt.is_set())
            battle=initial.get('battle',{})
            if (result['stop']=='sent' and initial.get('scene')=='battle' and battle.get('phase')!='询问'
                    and (a.get('target')=='逃跑' or a.get('target') not in battle.get('options',[]))
                    and result['state'].get('battle',{}).get('phase')=='等待或战斗文本'
                    and not paused and not interrupt.is_set()):
                advanced=action(dict(op='advance',source=a.get('source','agent')))
                result.update(advanced)
            return result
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
                elif before.get('scene')=='field' and 'A' in k.split() and done<len(buttons):
                    # Identical NPC text can leave both scene and last_text unchanged.
                    reason='decision'
                before=after
                if reason!='complete':break
            return dict(state=before,done=done,stop=reason)
        elif op=='atlas':
            from atlas import atlas
            s=state()
            if a.get('target')=='reachable':
                if 'map' not in s:raise ValueError('No current map')
                return atlas(folder,s['map'],position=(s['x'],s['y']),precise=True)
            return atlas(folder,s.get('map'),a.get('target'),(s.get('x'),s.get('y')))
        elif op=='memory':
            from adventure import CHANGES,NOTE_CHANGES
            writing=a.get('note') is not None or a.get('category') in CHANGES+NOTE_CHANGES
            if writing and (paused or owner!=a.get('source','agent')):
                raise ValueError('暂停或接管期间不能写入任务与笔记')
            return adventure().query(a.get('category'),a.get('note'),a.get('target'))
        elif op in ('look','plan','walk','approach','navigate'):
            s=state()
            from movement import TerrainMemory,travel
            memory=TerrainMemory(folder,seen)
            def refresh(v):
                return memory.observe(v,terrain(e,v))
            def move(key,frames,rest):
                return action(dict(op='press',key=key,source=a.get('source','agent'),
                                   frames=frames,rest=rest),stride=key in DIRECTIONS and frames==11)
            try:
                grid=refresh(s)
                if op=='look':return dict(state=s,grid=grid)
                if op=='navigate':
                    if s['scene']!='field':raise ValueError('请先结束对话')
                    from navigation import navigate
                    return navigate(folder,seen,s,a.get('target'),refresh,move,
                                    lambda:paused or interrupt.is_set())
                target=(int(a['x']),int(a['y']))
                avoid=a.get('avoid_grass',False)
                if type(avoid) is not bool:raise ValueError('avoid_grass must be boolean')
                if op=='plan':
                    try:return dict(path=route(s,grid,target,avoid_grass=avoid))
                    except ValueError as err:return dict(path=None,stop='no_route',reason=str(err))
                if s['scene']!='field':raise ValueError('请先结束对话')
                return travel(s,grid,target,op=='approach',refresh,move,
                              lambda:paused or interrupt.is_set(),avoid_grass=avoid)
            finally:
                if op in ('walk','approach','navigate') and e.frame!=s['frame']:
                    e.save(folder/'auto.state')
                memory.flush()
        elif op in ('press','timeline'):
            if paused:raise ValueError('paused')
            steps=segments(a)
            start_state=observe(e)
            prior=start_state.get('last_text')
            if op=='press' and a.get('key') in DIRECTIONS and start_state.get('scene')=='field':
                a=dict(a,depart=[start_state[k] for k in ('map','x','y','frame')])
            elapsed=0
            if stride:
                from player import landed
                from movement import stride_input
                def step_stride(key):
                    tick(key)
                    return state()
                held,rest=stride_input(start_state,a['key'],a['frames'],sum(n for _,n in steps),
                                       step_stride,lambda:landed(e),lambda:paused or interrupt.is_set())
                a=dict(a,frames=held,rest=rest)
            else:
                for key,duration in steps:
                    for _ in range(duration):
                        if paused or interrupt.is_set():break
                        tick(key)
                        elapsed+=1
                        state()
                    if paused or interrupt.is_set():break
            if op=='press' and not paused and not interrupt.is_set():
                # Wait for known transitions only. Raw timeline remains frame-exact.
                menu_return=start_state.get('scene') in ('party','bag') and a.get('key')=='B'
                warp_started=False
                save_return=0
                for wait_frame in range(160):
                    current=state()
                    shop=current.get('scene') in ('shop_buy','bag') and current.get('text_box')=='opening'
                    returning=menu_return and current.get('scene') in ('field','field_return','menu_transition')
                    warp_started=warp_started or current.get('warping',False)
                    warp=current.get('warping') or (warp_started and current.get('scene') in ('special','intro_or_transition'))
                    if current.get('scene')=='saving':save_return=48
                    elif current.get('scene')=='field' and save_return:save_return-=1
                    else:save_return=0
                    # Some floor triggers run a short script after landing.
                    busy=stride and current.get('scene')=='field' and current.get('script_idle') is False and wait_frame<12
                    bag_open=current.get('scene')=='bag_transition' or (
                        current.get('scene')=='bag' and current.get('ready') and not current.get('stable'))
                    if paused or interrupt.is_set() or not (bag_open or busy or shop or returning or warp or save_return
                            or current.get('scene')=='summary_transition'):break
                    tick('')
            if not stride:e.save(folder/'auto.state')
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
            return dict(path=str(p),frame=e.frame)
        elif op=='journal':
            p=folder/'journal.md'
            if a.get('note'):
                with p.open('a',encoding='utf8') as f:print(f"- [{e.frame}] {a['note']}",file=f)
            return dict(notes=p.read_text('utf8')[-3000:] if p.exists() else '')
        elif op=='map':
            from collections import Counter
            target=a.get('target')
            if target=='full':return dict(visited=sorted(seen))
            if target:return dict(visited=sorted(p for p in seen if p[0]==target))
            return dict(total=len(seen),counts=dict(Counter(p[0] for p in seen)))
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
        if op=='save':s.update(saved=True,slot=slot)
        if op=='observe':s.update(owner=owner,realtime=realtime,speed=speed,speed_locked=speed_locked)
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
        if self.path=='/instance':return self.reply(dict(id=os.environ.get('GBA_INSTANCE'),session=session_id))
        if self.path=='/':return self.reply(Path('watch.html').read_bytes(),'text/html; charset=utf-8')
        if self.path=='/live':return self.reply(Path('live.html').read_bytes(),'text/html; charset=utf-8')
        if self.path=='/live/status':
            from presentation import live_view
            return self.reply(live_view(live_state,commentary.lines,owner,paused,speed,e.audio_id,e.rate))
        if self.path=='/sound.js':return self.reply(Path('sound.js').read_bytes(),'text/javascript; charset=utf-8')
        if self.path=='/memory':
            # The projection has a separate short lock, independent of gameplay.
            return self.reply(adventure().query())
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
            snapshot=live_state
            return self.reply(dict(frame=snapshot['frame'] if snapshot else e.frame,realtime=realtime,paused=paused,state=snapshot,commentary=commentary.lines,events=history[:],visited=len(seen),profile=profile,speed=speed,speed_locked=speed_locked,owner=owner,audio=e.audio_id,rate=e.rate))
        self.send_error(404)
    def do_POST(self):
        global paused,realtime
        if not self.valid() or self.headers.get('X-GBA')!='local':return self.send_error(403)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<=16384:raise ValueError('size')
            a=json.loads(self.rfile.read(n))
            op=a.get('op','observe')
            remark=None
            if 'say' in a or op=='say':
                if a.get('source','agent')!='agent' or op in ('pause','resume','shutdown','realtime','takeover','release'):
                    raise ValueError('此操作不支持解说')
                remark=Commentary.clean(a.pop('say',None))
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
            with lock:
                if remark and (owner!='agent' or paused or interrupt.is_set()):
                    raise ValueError('暂停或接管期间不能解说')
                result=dict(spoken=True) if op=='say' else present(op,action(a))
                if remark:
                    warning=commentary.publish(remark)
                    if warning:result['commentary_warning']=warning
                if (a.get('source','agent')=='agent' and owner=='agent' and not paused
                        and ('scene' in result or 'state' in result)):
                    hints=adventure().take_hints()
                    if hints:result=dict(result,recall=hints)
            self.reply(result)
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
    commentary=Commentary(folder)
    history=[];paused=False
    e.step()
    if (folder/'auto.state').exists():restore(folder/'auto.state')
    else:e.step('',121)
    record(dict(op='boot',profile=profile),state())
    adventure().publish_brief()
    history.append(dict(action={'op':'boot'},state=state()))
    (ROOT/'data/port.txt').write_text(str(port),'ascii')
    threading.Thread(target=idle_frames,daemon=True).start()
    server.serve_forever()
    server.server_close()

