"""EX+ DP runtime views. Offsets scoped to the ROM digest in adapter.py."""
import struct,re
from collections import deque
from emerald import chinese
from engine import c
def read(b,i,fmt='I'):
    return struct.unpack_from('<'+fmt,b,i)[0]
def moves(e,r,p,q):
    if not hasattr(e,'move_names'):
        with e.path.open('rb') as f:
            f.seek(0x31977c)
            e.move_names=f.read(13*355)
    out=[]
    for i,m in enumerate(struct.unpack_from('<4H',r,p)):
        if m:
            name=chinese(e.move_names[m*13:m*13+13]) if m<355 else None
            out.append(dict(id=m,name=name,pp=r[q+i]))
    return out
def member(r,p):
    level=r[p+84]
    stats=struct.unpack_from('<7H',r,p+86)
    if 0<level<=100 and stats[0]<=stats[1]<=999 and stats[1]:
        return dict(name=chinese(r[p+8:p+18]),level=level,status_bits=read(r,p+80),
                    **dict(zip('hp max_hp attack defense speed sp_attack sp_defense'.split(),stats)))
def battler(r,p):
    return dict(name=chinese(r[p+48:p+58]),level=r[p+42],hp=read(r,p+40,'H'),max_hp=read(r,p+44,'H'))
def view(e,r,s):
    iw=c.string_at(e.iw,32768)
    tasks={read(iw,i) for i in range(0x5e00,0x6080,40) if iw[i+4]==1}
    cb=read(iw,0x22c4)
    n=r[0x244e9]
    if 0<n<=6:
        s['party']=[m for i in range(n) if (m:=member(r,0x244ec+i*100))]
    from inventory import shopping
    if shopping(r,iw,s,tasks,cb):return
    if cb==0x8038421:
        double=bool(read(r,0x22fec)&1)
        controls={0x8057589:'指令',0x8057bfd:'招式',0x8057825:'目标'}
        slots=[0,2] if double else [0]
        active=next((i for i in slots if read(iw,0x5d60+4*i) in controls),None)
        slot=active or 0
        team=[battler(r,0x24084+88*i) for i in range(4 if double else 2)]
        phase=controls.get(read(iw,0x5d60+4*slot),'等待或战斗文本')
        s['scene']='battle'
        b=s['battle']=dict(player=team[slot],opponent=team[1],active=active,double=double,
                    moves=moves(e,r,0x24090+88*slot,0x240a8+88*slot),phase=phase)
        end=read(r,0x201b0)-0x2000000
        if 0x22e2c<end<=0x22fec:
            text=chinese(r[0x22e2c:end]).strip()
            if text:
                s.update(last_text=text,printing=bool(r[0x201cc]))
                if active is None and text.endswith('？'):
                    b.update(phase='询问',prompt=text)
        if double:
            b['slots']=team
            b['allies']=[0,2]
            b['opponents']=[1,3]
        if phase=='指令':b.update(options=['战斗','背包','精灵','逃跑'],cursor=r[0x244ac+slot])
        if phase=='招式':b.update(cursor=r[0x244b0+slot])
        if phase=='目标':
            target=iw[0x5d74]
            b.update(target=target,target_is_ally=target in slots)
        return
    if 0x809fa35 in tasks:
        names=['图鉴','精灵','背包','导航','训练师','保存','设置','退出']
        s.update(scene='menu',cursor=r[0x3760e],options=[names[i] if i<len(names) else str(i) for i in r[0x37610:0x37610+min(12,r[0x3760f])]])
        return
    if cb==0x81b01b1:
        s.update(scene='party',cursor=r[0x3ced1])
        if 0x81b3731 in tasks:s.update(scene='party_actions',action_cursor=r[0x3cd92],action_count=r[0x3cd94]+1,first_action='查看属性')
        return
    if cb==0x81bfab5:
        s.update(scene='summary')
        if read(r,16)==0x20244ec:
            s.update(page=r[0x40d0],member=member(r,28),moves=moves(e,r,0x94,0x9c))
        return
    if cb==0x81aad5d:
        s.update(scene='bag')
        return
    if cb==0x81341e1:
        s.update(scene='starter',cursor=read(iw,0x5e08,'H'))
        return
    if cb not in (0x8085e5d,0x802f6b1):
        s.update(scene='special')
        return
    field='map' in s and 0x809d88d in tasks
    s['scene']='field' if field else 'intro_or_transition'
    if 0x80e215d in tasks:s.update(scene='choice',options=['是','否'],cursor=r[0x3cd92])
    elif 0x8098155 in tasks:s['scene']='dialogue'
    end=read(r,0x201b0)-0x2000000
    if 0x21fc4<end<=0x223ac:
        t=chinese(r[0x21fc4:end]).strip()
        if t and not t.startswith('[f9]'):
            s.update(last_text=t[-320:],printing=bool(r[0x201cc]))
            labels=list(re.finditer(r'(?:^|\n)([一-鿿a-zA-Z·？]{1,12})(?:：|\[f0\])',t))
            if labels:
                tag=labels[-1]
                s.update(speaker=tag[1],speaker_source='文本署名',last_text=t[tag.end():][-320:])
            elif t.startswith('（'):s.update(speaker=None,speaker_source='疑似内心独白')
            else:s.update(speaker=None,speaker_source='未署名')
    if field:
        s['facing']={1:'DOWN',2:'UP',3:'LEFT',4:'RIGHT'}.get(r[0x37368]&15)
def terrain(e,s):
    if s.get('scene') not in ('field','dialogue','choice'):raise ValueError('请在地图场景操作')
    r=c.string_at(e.ram,262144)
    w,h,p=struct.unpack('<III',c.string_at(e.iw+0x5dc0,12))
    p-=0x2000000
    if not (15<w<512 and 14<h<512 and 0<=p<=len(r)-2*w*h):raise ValueError('地图尚未就绪')
    x,y=s['x'],s['y']
    actors={}
    for i in range(1,16):
        a=0x37350+i*36
        if r[a]&1 and not r[a+1]&32:
            u,v=struct.unpack_from('<hh',r,a+16)
            actors[u-7,v-7]=r[a+8]
    left,top=max(0,x-8),max(0,y-6)
    rows=[]
    heights=[]
    for j in range(top,min(y+7,h-14)):
        line=''
        heights.append([])
        for i in range(left,min(x+9,w-15)):
            tile=read(r,p+2*((j+7)*w+i+7),'H')
            heights[-1].append(tile>>12)
            wall=tile&3072
            line+='@' if (i,j)==(x,y) else 'N' if (i,j) in actors else '#' if wall else '.'
        rows.append(line)
    return dict(heights=heights,exits=exits(e,dict(origin=[left,top],rows=rows)),origin=[left,top],rows=rows,legend='@自己 N人物或物体 #碰撞 .可能可走')
def route(s,grid,target):
    x,y=grid['origin'];rows=grid['rows']
    q=deque([(s['x'],s['y'],[])]);seen=set()
    while q:
        i,j,path=q.popleft()
        if (i,j)==target:return path
        if (i,j) in seen:continue
        seen.add((i,j))
        for k,dx,dy in [('UP',0,-1),('DOWN',0,1),('LEFT',-1,0),('RIGHT',1,0)]:
            a,b=i+dx,j+dy
            if 0<=b-y<len(rows) and 0<=a-x<len(rows[b-y]) and rows[b-y][a-x]=='.':
                h=grid.get('heights')
                if h:
                    u,v=h[j-y][i-x],h[b-y][a-x]
                    if u!=v and u not in (0,15) and v not in (0,15):continue
                q.append((a,b,path+[k]))
    raise ValueError('局部区域无可达路径')

def exits(e,grid):
    """Only return warp tiles inside the observed rectangle, hiding destinations."""
    pointer=int.from_bytes(c.string_at(e.ram+0x3731c,4),'little')-0x8000000
    x,y=grid['origin']
    rows=grid['rows']
    if not rows or pointer<0:return []
    with e.path.open('rb') as f:
        f.seek(pointer)
        header=f.read(12)
        if len(header)!=12:return []
        off=read(header,8)-0x8000000
        if off<0:return []
        f.seek(off)
        data=f.read(header[1]*8)
    return [(i,j) for i,j,*_ in struct.iter_unpack('<hhBBBB',data[:len(data)//8*8])
            if y<=j<y+len(rows) and x<=i<x+len(rows[j-y])]



