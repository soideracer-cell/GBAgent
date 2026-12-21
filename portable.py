"""Local Windows launcher. Each extracted folder owns a separate session."""
import os,sys,time,subprocess,json,urllib.request,hashlib,webbrowser,msvcrt,runpy
from pathlib import Path
ROOT=Path(__file__).resolve().parent
if __name__=='__main__':sys.path.insert(0,str(ROOT))
identity=hashlib.sha256(os.path.normcase(str(ROOT)).encode()).hexdigest()
portfile=ROOT/'data'/'port.txt'
client=urllib.request.build_opener(urllib.request.ProxyHandler({}))

def instance():
    try:
        port=int(portfile.read_text('ascii'))
        if 0<port<65536:
            with client.open(f'http://127.0.0.1:{port}/instance',timeout=.6) as res:
                info=json.load(res)
                if info.get('id')==identity:return str(port),info.get('session')
    except (OSError,ValueError):pass

def find():
    current=instance()
    return current[0] if current else None

def start():
    with open(ROOT/'data/launch.lock','a+b') as handle:
        handle.seek(0)
        msvcrt.locking(handle.fileno(),msvcrt.LK_LOCK,1)
        port=find()
        if port:return port
        path=ROOT/'data/game.gba'
        if not path.is_file():
            raise RuntimeError('请先将自己的 ROM 放到 data 文件夹并命名为 game.gba')
        env=os.environ.copy()
        speed=env.get('GBA_SPEED','1')
        if speed not in ('1','2','4','10'):raise ValueError('GBA_SPEED 应为 1、2、4 或 10')
        env.update(GBA_PORT='0',GBA_PROFILE='',GBA_SPEED=speed,GBA_INSTANCE=identity)
        with open(ROOT/'data/session.log','wb') as log:
            proc=subprocess.Popen([sys.executable,'-B','-X','utf8','server.py'],env=env,cwd=ROOT,
                stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
        for _ in range(100):
            time.sleep(.1)
            port=find()
            if port:return port
            if proc.poll() is not None:break
        raise RuntimeError('启动失败，请查看 data/session.log')

_connected=None
_needs_observe=False

def call(**data):
    """Local helper entry point. Never retry a possibly executed input."""
    global _connected,_needs_observe
    from agent import request_at
    current=instance()
    if not current:
        start()
        current=instance()
        if not current:raise RuntimeError('服务尚未就绪')
    if _connected and current!=_connected:_needs_observe=True
    if _needs_observe and data.get('op') not in ('observe','inspect'):
        raise RuntimeError('连接已中断，先调用 observe 或 inspect 核对恢复状态')
    _connected=current
    try:
        result=request_at(current[0],**data)
    except (OSError,EOFError) as exc:
        _needs_observe=True
        raise RuntimeError('服务连接中断，操作结果未知，请先 observe') from exc
    _needs_observe=False
    return result

def main():
    args=sys.argv[1:]
    op=args[0] if args else 'open'
    if op=='run':
        if len(args)<2 or Path(args[1]).suffix.lower()!='.py' or not Path(args[1]).is_file():
            raise ValueError('用法：gba.cmd run 脚本.py [参数...]')
        os.environ['GBA_PORT']=start()
        sys.argv=args[1:]
        sys.path.append(str(Path(args[1]).resolve().parent))
        runpy.run_path(args[1],run_name='__main__')
        return
    if op in ('help','-h','--help') or '--help' in args:
        from agent import HELP
        print(HELP)
        return
    port=find() if op=='stop' else start()
    if not port:
        print('服务未运行')
        return
    os.environ['GBA_PORT']=port
    if op in ('open','start'):
        url=f'http://127.0.0.1:{port}/'
        print(url)
        if op=='open':webbrowser.open(url)
    elif op=='stop':
        from agent import call
        print(json.dumps(call(op='shutdown')))
        for _ in range(30):
            if not find():break
            time.sleep(.1)
    else:
        runpy.run_path(str(ROOT/'agent.py'),run_name='__main__')
if __name__=='__main__':
    try:main()
    except Exception as exc:
        print(str(exc),file=sys.stderr)
        sys.exit(1)
