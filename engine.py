import ctypes as c, os, hashlib
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parent
dll=c.CDLL(str(ROOT/'core/mgba_libretro.dll'))
P,U,S,B=c.c_void_p,c.c_uint,c.c_size_t,c.c_bool
class AVInfo(c.Structure):
    _fields_=[('geometry',U*4),('aspect',c.c_float),('fps',c.c_double),('rate',c.c_double)]

class Game(c.Structure):
    _fields_=[('path',c.c_char_p),('data',P),('size',S),('meta',c.c_char_p)]
def fn(name,result,*args):
    f=getattr(dll,'retro_'+name)
    f.restype=result
    f.argtypes=args
    return f
keys='B Y SELECT START UP DOWN LEFT RIGHT A X L R'.split()
class Engine:
    def __init__(self,path):
        self.path=path
        self.sha=hashlib.sha256(path.read_bytes()).hexdigest()
        self.mask=self.frame=0
        self.callbacks=[]
        self.image=None
        self.fmt=0
        def env(cmd,data):
            if cmd&65535==36:
                m=c.cast(data,c.POINTER(P))[0]
                d=c.cast(m,c.POINTER(S))
                if d[11]==0x2000000 and d[14]==262144:self.ram=d[9];self.iw=d[1]
                return True
            if cmd==10:
                self.fmt=c.cast(data,c.POINTER(c.c_int))[0]
                return self.fmt in (0,1,2)
            if cmd==3:
                c.cast(data,c.POINTER(B))[0]=False
                return True
            return False
        def video(p,w,h,pitch):
            if p:
                self.image=Image.frombytes('RGB',(w,h),c.string_at(p,pitch*h),'raw',['BGR;15','BGRX','BGR;16'][self.fmt],pitch)
        def register(name,f,*types):
            cb=c.CFUNCTYPE(*types)(f)
            self.callbacks.append(cb)
            fn('set_'+name,None,P)(cb)
        register('environment',env,B,U,P)
        register('video_refresh',video,None,P,U,U,S)
        from collections import deque
        from threading import Lock
        self.audio=deque(maxlen=96)
        self.audio_id=0
        self.audio_lock=Lock()
        def push(chunk):
            with self.audio_lock:
                self.audio_id+=1
                self.audio.append((self.audio_id,chunk))
        def batch(p,n):
            if p and n:push(c.string_at(p,4*n))
            return n
        import struct
        register('audio_sample',lambda l,r:push(struct.pack('<hh',l,r)),None,c.c_short,c.c_short)
        register('audio_sample_batch',batch,S,P,S)
        register('input_poll',lambda:None,None)
        register('input_state',lambda port,device,index,key:int(port==0 and key<16 and self.mask>>key&1),c.c_short,U,U,U,U)
        fn('init',None)()
        if not fn('load_game',B,P)(c.byref(Game(str(path).encode(),None,0,None))): raise RuntimeError('ROM load failed')
        av=AVInfo()
        fn('get_system_av_info',None,P)(c.byref(av))
        self.rate=int(av.rate)
        self.run=fn('run',None)
        self.size=fn('serialize_size',S)()
        self.addr=fn('get_memory_data',P,U)
        self.length=fn('get_memory_size',S,U)
    def step(self,key='',n=1):
        self.mask=sum(1<<keys.index(k) for k in set(key.upper().split()))
        for _ in range(n):
            self.run()
            self.frame+=1
        self.mask=0
    def memory(self,i=2):
        return c.string_at(self.addr(i),self.length(i))
    def save(self,p):
        buf=c.create_string_buffer(self.size)
        if not fn('serialize',B,P,S)(buf,self.size):raise RuntimeError('save failed')
        tmp=p.with_suffix('.tmp')
        tmp.write_bytes(self.sha.encode()+self.frame.to_bytes(8,'little')+buf.raw)
        tmp.replace(p)
    def load(self,p):
        buf=p.read_bytes()
        if len(buf)!=72+self.size or buf[:64]!=self.sha.encode():raise ValueError('incompatible save')
        if not fn('unserialize',B,P,S)(buf[72:],self.size):raise RuntimeError('restore failed')
        with self.audio_lock:self.audio.clear()
        self.frame=int.from_bytes(buf[64:72],'little')
        self.image=None


