"""Local Windows launcher. Each extracted folder owns a separate session."""
import os,sys,time,subprocess,json,urllib.request,hashlib,webbrowser,msvcrt
from pathlib import Path
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
identity=hashlib.sha256(os.path.normcase(str(ROOT)).encode()).hexdigest()
portfile=ROOT/'data'/'port.txt'
client=urllib.request.build_opener(urllib.request.ProxyHandler({}))

def find():
    try:
        port=int(portfile.read_text('ascii'))
        if 0<port<65536:
            with client.open(f'http://127.0.0.1:{port}/instance',timeout=.6) as res:
                if json.load(res).get('id')==identity:return str(port)
    except (OSError,ValueError):pass

def start():
    with open('data/launch.lock','a+b') as handle:
        handle.seek(0)
        msvcrt.locking(handle.fileno(),msvcrt.LK_LOCK,1)
        port=find()
        if port:return port
        path=ROOT/'data/game.gba'
        if not path.is_file():
            raise RuntimeError('请先将自己的 ROM 放到 data 文件夹并命名为 game.gba')
        env=os.environ.copy()
        speed=env.get('GBA_SPEED','1')
        if speed not in ('1','2','4'):raise ValueError('GBA_SPEED 应为 1、2 或 4')
        env.update(GBA_PORT='0',GBA_PROFILE='',GBA_SPEED=speed,GBA_INSTANCE=identity)
        with open('data/session.log','wb') as log:
            proc=subprocess.Popen([sys.executable,'-B','-X','utf8','server.py'],env=env,
                stdin=subprocess.DEVNULL,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
        for _ in range(100):
            time.sleep(.1)
            port=find()
            if port:return port
            if proc.poll() is not None:break
        raise RuntimeError('启动失败，请查看 data/session.log')

def main():
    args=sys.argv[1:]
    op=args[0] if args else 'open'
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
        import runpy
        runpy.run_path(str(ROOT/'agent.py'),run_name='__main__')
if __name__=='__main__':
    try:main()
    except Exception as exc:
        print(str(exc),file=sys.stderr)
        sys.exit(1)
