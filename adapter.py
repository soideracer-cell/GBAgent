from engine import c
from emerald import chinese
import struct
SHA='943ca7d59a85bd5d2d9d7b11c5d502669871ef229ad32fa5ef1aa89959d5aaf5'
def observe(e):
    result=dict(frame=e.frame,profile='GBA')
    if e.sha!=SHA or not hasattr(e,'ram'):return result
    result['profile']='漆黑的魅影 EX+ DP'
    r=c.string_at(e.ram,262144)
    ptr=int.from_bytes(c.string_at(e.iw+0x5d8c,4),'little')-0x2000000
    if 0x25000<=ptr<0x26000:
        x,y,g,m=struct.unpack_from('<hhBB',r,ptr)
        if 0<=x<1024 and 0<=y<1024 and g<64 and any((x,y,g,m)):
            result.update(map=f'{g}.{m}',x=x,y=y)
    from player import view
    view(e,r,result)
    from presentation import stable_screen
    # EX+ DP palette fade is active before some menu handlers accept input.
    moving=result.get('scene')=='field' and r[0x37360:0x37364]!=r[0x37364:0x37368]
    result['stable']=not (r[0x37fdb]&0x80 or moving) and stable_screen(result)
    return result
