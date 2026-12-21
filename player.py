"""EX+ DP runtime views. Offsets scoped to the ROM digest in adapter.py."""
import struct,re
from movement import route
from emerald import chinese
from engine import c
def read(b,i,fmt='I'):
    return struct.unpack_from('<'+fmt,b,i)[0]
def move_name(e,m):
    if not hasattr(e,'move_names'):
        with e.path.open('rb') as f:
            # EX+ DP relocated the 13-byte records, including the expanded set.
            f.seek(0x1902000)
            e.move_names=f.read(13*472)
    return chinese(e.move_names[m*13:m*13+13]) if 0<m<472 else None

def moves(e,r,p,q):
    out=[]
    for i,m in enumerate(struct.unpack_from('<4H',r,p)):
        if m:
            name=move_name(e,m)
            out.append(dict(id=m,name=name,pp=r[q+i]))
    return out
def status_name(bits):
    if bits & 7:return '睡眠'
    for mask,name in ((128,'剧毒'),(8,'中毒'),(16,'灼伤'),(32,'冰冻'),(64,'麻痹')):
        if bits & mask:return name
    return '异常' if bits else '正常'

def member(r,p):
    level=r[p+84]
    stats=struct.unpack_from('<7H',r,p+86)
    if 0<level<=100 and stats[0]<=stats[1]<=999 and stats[1]:
        return dict(name=chinese(r[p+8:p+18]),level=level,status_bits=read(r,p+80),status=status_name(read(r,p+80)),
                    **dict(zip('hp max_hp attack defense speed sp_attack sp_defense'.split(),stats)))
def battler(r,p):
    return dict(name=chinese(r[p+48:p+58]),level=r[p+42],hp=read(r,p+40,'H'),max_hp=read(r,p+44,'H'))
def battle_opcode(e,r):
    # Only the current instruction, never read ahead in a battle script.
    address=read(r,0x24214)
    if not 0x8000000<=address<0xa000000:return None
    if getattr(e,'instruction_address',None)!=address:
        with e.path.open('rb') as f:
            f.seek(address-0x8000000)
            e.instruction=f.read(1)
        e.instruction_address=address
    return e.instruction

def view(e,r,s):
    iw=c.string_at(e.iw,32768)
    tasks={read(iw,i) for i in range(0x5e00,0x6080,40) if iw[i+4]==1}
    cb=read(iw,0x22c4)
    n=r[0x244e9]
    if 0<n<=6:
        s['party']=[m for i in range(n) if (m:=member(r,0x244ec+i*100))]
    if len(s.get('party',[]))!=n:s.pop('party',None)
    from storage import storage_view
    if storage_view(r,iw,s,tasks,cb):
        if cb==0x80c7d55:
            # The party count is only recomputed on leaving the PC.
            s['party']=[m for j in range(6) if (m:=member(r,0x244ec+100*j))]
        return
    from inventory import shopping
    if shopping(r,iw,s,tasks,cb):return
    if cb==0x8134c9d:
        from wall_clock import clock_view
        s.update(clock_view(iw,r))
        return
    if cb==0x80e4f59:
        from naming import keyboard
        s.update(scene='special')
        s.update(keyboard(r,iw))
        return
    if cb==0x8085e51 and 0x80b05f1 in tasks:
        s.update(scene='encounter')
        return
    if cb in (0x80860c9,0x80860f5,0x80861cd):
        s.update(scene='field_return')
        return
    if cb in (0x81aad8d,0x8059d51,0x8086195):
        s.update(scene='bag_transition')
        return
    if cb==0x81bfae5:
        s.update(scene='summary_transition')
        return
    if cb==0x813e3a5 and 0x813e571 in tasks:
        task=next(j for j in range(0x5e00,0x6080,40) if iw[j+4] and read(iw,j)==0x813e571)
        s.update(scene='evolution',text_box='animation')
        end=read(r,0x201b0)-0x2000000
        stage=read(iw,task+8,'H')
        start=0x21fc4 if 0x21fc4<end<=0x223ac else 0x22e2c
        if stage>1 and start<end<=0x22fec and (start==0x21fc4 or stage>=15):
            text=chinese(r[start:end]).strip()
            active,phase=r[0x201cb:0x201cd]
            s.update(last_text=text,printing=active==1 and phase==0)
            if active==1 and (phase,r[end-1]) in ((2,0xfb),(3,0xfa)):
                s['text_box']='page_wait'
            # Evolution uses the battle cursor but a distinct task/substate.
            if (stage==22 and read(iw,task+20,'H')==4 and not active
                    and r[0x24333]<2 and text.endswith(('？','?'))):
                s.update(scene='choice',text_box='choice',prompt=text,learning=True,
                         options=['是','否'],cursor=r[0x24333])
        return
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
        opcode=battle_opcode(e,r) if active is None else None
        if opcode==bytes([0x6c]) and not double:
            b['level_panel']=True
        end=read(r,0x201b0)-0x2000000
        if 0x22e2c<end<=0x22fec and (r[0x201cb]==1 or r[end-1]==0xff):
            text=chinese(r[0x22e2c:end]).strip()
            if text:
                b['text_active']=r[0x201cb]==1
                s.update(last_text=text,printing=b['text_active'] and r[0x201cc]==0)
                if active is None and r[0x201cb]==1 and (r[0x201cc],r[end-1]) in ((2,0xfb),(3,0xfa)):
                    b['page_wait']=True
                if active is None and r[0x201cb:0x201cd]==bytes((1,1)) and r[end-2:end]==bytes((0xfc,9)):
                    b['page_wait']=True
                # Old text persists after a prompt is answered. Only report
                # a choice when the corresponding input handler owns it.
                prompt=text.replace('\n','')
                if (not double and not b['text_active'] and r[0x24333]<2 and
                    ((opcode==bytes([0x67]) and '替换精灵' in prompt) or
                     (opcode==bytes([0xf3]) and '昵称' in prompt) or
                     (opcode==b'\x5a' and '删除一个技能' in prompt) or
                     (opcode==b'\x5b' and '放弃习得' in prompt))):
                    b.update(phase='询问',prompt=text,options=['是','否'],cursor=r[0x24333])
                elif active is None and b['text_active'] and b.get('page_wait') and text.endswith(('？','?')):
                    b.update(phase='询问',prompt=text)
                elif not b['text_active'] and text.endswith(('？','?')) and 'prompt' not in b:
                    # An inactive question may be stale. It never authorizes input.
                    if active is None and '做什么' not in prompt:
                        b['unrecognized_prompt']=True
                    s.pop('last_text',None)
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
        # The start menu task survives while nested save prompts own input.
        handler=read(iw,0x5df4)
        save_step=read(r,0x3761c)
        prompts={0x80a0109:'保存游戏进度',0x80a01ed:'覆盖原有进度吗？'}
        if handler==0x809fe45 and save_step in prompts and r[0x3cd92]<2:
            s.update(scene='choice',text_box='choice',prompt=prompts[save_step],
                     options=['是','否'],cursor=r[0x3cd92])
            return
        if handler==0x809fe45 and save_step in (0x80a017d,0x80a01d1,0x80a0235,0x80a024d,0x80a02b1,0x80a02d9):
            s.update(scene='saving')
            return
        if handler!=0x809fac5:
            s.update(scene='menu_transition')
            return
        names=['图鉴','精灵','背包','导航','训练师','保存','设置','退出']
        s.update(scene='menu',cursor=r[0x3760e],options=[names[i] if i<len(names) else str(i) for i in r[0x37610:0x37610+min(12,r[0x3760f])]])
        return
    if cb==0x81b01b1:
        s.update(scene='party',cursor=r[0x3ced1],party_mode=r[0x3ced0],ready=0x81b1371 in tasks)
        if 0x81b6795 in tasks and 0x81b1b8d in tasks:
            s['battle_item_message']=True
        # Only known item result handlers, with the message printer awaiting input.
        if (0x81b1b8d in tasks and tasks.intersection((0x81b6795,0x81b8105))
                and r[0x202a3:0x202a5]==bytes((1,1))):
            s['text_box']='item_message'
            end=read(r,0x20288)-0x2000000
            if 0x21fc4<end<=0x223ac:s['last_text']=chinese(r[0x21fc4:end])
        if 0x81b3731 in tasks:
            count=r[0x3cd94]+1
            s.update(scene='party_actions',action_cursor=r[0x3cd92],action_count=count)
            # Runtime action IDs index the party menu text table. Field moves
            # may precede the normal entries, so keep their original positions.
            base=read(r,0x3cec4)-0x2000000
            if 0<=base<len(r)-24 and 1<=count<=8 and r[base+23]==count and r[0x3cd92]<count:
                labels=['概况','换位','取消','道具','给予','拿出','邮件','拿出邮件','阅读','取消','换上','换上']
                ids=r[base+15:base+15+count]
                options=[labels[i] if i<len(labels) else None for i in ids]
                if all(options):s.update(options=options,first_action=options[0])
                else:s['party_options']=options
        return
    if cb==0x81bfab5:
        s.update(scene='summary')
        # The summary screen allocates at a different offset in battle.
        base=read(r,0x3cf1c)-0x2000000
        if not (0<=base<=len(r)-0x40c7 and read(r,base)==0x20244ec):
            base=read(r,0x3cec4)-0x2000000
        if 0<=base<=len(r)-0x40c7 and read(r,base)==0x20244ec:
            s.update(page=r[base+0x40c0],member=member(r,base+12),
                     member_index=r[base+0x40be],exp=read(r,base+0x80),ready=0x81c0511 in tasks,
                     moves=moves(e,r,base+0x84,base+0x8c))
            if 0x81c174d in tasks and r[base+0x40c6]<=4:
                ident=read(r,base+0x40c4,'H')
                s.update(cursor=r[base+0x40c6],new_move=dict(id=ident,name=move_name(e,ident)))
        return
    if cb==0x81aad5d:
        s.update(scene='bag')
        return
    if cb==0x81341e1:
        index=read(iw,0x5e08,'H')
        if 0x8134401 in tasks and r[0x3cd92]<2:
            s.update(scene='choice',prompt='确认初始精灵',starter_index=index,
                     options=['是','否'],cursor=r[0x3cd92],text_box='choice')
        else:
            s.update(scene='starter',cursor=index,ready=0x813425d in tasks)
        return
    if cb==0x8085fcd:
        s.update(scene='field_return',warping=True)
        return
    if cb!=0x8085e5d:
        from opening import opening
        screen=opening(cb,tasks,iw,r)
        if screen:
            s.update(screen)
            if cb!=0x802f6b1 or screen['scene']=='main_menu':return
    if cb not in (0x8085e5d,0x802f6b1):
        s.update(scene='special')
        return
    if 0x80af661 in tasks:
        s.update(scene='field_return')
        return
    if tasks.intersection((0x80afa0d,0x80af439,0x80afa89,0x80af611)):
        s['warping']=True
    field='map' in s and 0x809d88d in tasks
    s.setdefault('scene','field' if field else 'intro_or_transition')
    if 0x80e215d in tasks:
        # The yes/no task discards input during the opening delay.
        task=next(i for i in range(0x5e00,0x6080,40) if iw[i+4]==1 and read(iw,i)==0x80e215d)
        s.update(scene='choice',options=['是','否'],cursor=r[0x3cd92],ready=read(iw,task+12,'H')>=5)
    elif 0x8098155 in tasks:s['scene']='dialogue'
    # A message task can finish while its window remains on screen.
    if s['scene'] in ('field','dialogue','choice'):
        s.setdefault('text_box',{'choice':'choice','dialogue':'active'}.get(s['scene'],'unknown'))
    # Field scripts may yield to a special animation with no message task.
    if s['scene']=='field':
        s['script_idle']=iw[0xe41]==0 and iw[0xe38]==2
        if not s['script_idle']:s['text_box']='script_busy'
    end=read(r,0x201b0)-0x2000000
    if 0x21fc4<end<=0x223ac:
        # EX+ DP printer: active byte, then state. Cross-check the consumed
        # control byte so a stale cursor alone cannot authorize input.
        active,phase=r[0x201cb:0x201cd]
        if s.get('text_box')=='script_busy' and active==1:
            s.update(scene='dialogue',text_box='active')
        if cb==0x802f6b1 and s['scene'] in ('intro_or_transition','intro_animation') and active==1:
            s.update(scene='dialogue',text_box='active')
        if s['scene']=='dialogue' and active==1 and (phase,r[end-1]) in ((2,0xfb),(3,0xfa)):
            s['text_box']='page_wait'
        # The script keeps the native callback address after returning to
        # bytecode mode. Only mode 2 is actually waiting for a button.
        if (s['scene']=='field' and iw[0xe41]==2
                and read(iw,0xe44)==0x809ac99 and active==0 and r[end-1]==0xff):
            s.update(scene='dialogue',text_box='end_wait')
        if s['scene']=='intro_animation':return
        t=chinese(r[0x21fc4:end]).strip()
        if t and not t.startswith('[f9]'):
            s.update(last_text=t[-320:],printing=r[0x201cb]==1 and r[0x201cc]==0)
            labels=list(re.finditer(r'(?:^|\n)([一-鿿a-zA-Z·？]{1,12})(?:：|\[f0\])',t))
            if labels:
                tag=labels[-1]
                s.update(speaker=tag[1],speaker_source='文本署名',last_text=t[tag.end():][-320:])
            elif t.startswith('（'):s.update(speaker=None,speaker_source='疑似内心独白')
            else:s.update(speaker=None,speaker_source='未署名')
    if field:
        s['facing']={1:'DOWN',2:'UP',3:'LEFT',4:'RIGHT'}.get(r[0x37368]&15)
def landed(e):
    # EX+ DP keeps the previous tile until the walking/jumping animation ends.
    coords=c.string_at(e.ram+0x37360,8)
    return coords[:4]==coords[4:]

def tile_kinds(e,r):
    # EX+ DP uses two 512-tile banks. Cache only metatile attributes,
    # never read map contents beyond the local RAM window.
    layout=read(r,0x37318)
    if not 0x8000000<=layout<0xa000000:
        return {}
    cached=getattr(e,'terrain_cache',None)
    if cached and cached[0]==layout:
        return cached[1]
    kinds={}
    with e.path.open('rb') as f:
        def rom(addr,size):
            if not 0x8000000<=addr<=0xa000000-size:return b''
            f.seek(addr-0x8000000)
            return f.read(size)
        banks=rom(layout+16,8)
        if len(banks)!=8:return kinds
        for bank,tileset in enumerate(struct.unpack('<II',banks)):
            ptr=rom(tileset+16,4)
            if len(ptr)!=4:continue
            attrs=rom(read(ptr,0),1024)
            kinds.update((bank*512+i,behavior) for i,behavior in enumerate(attrs[::2]) if behavior)
    e.terrain_cache=(layout,kinds)
    return kinds


def terrain(e,s):
    if s.get('scene') not in ('field','dialogue','choice'):raise ValueError('请在地图场景操作')
    r=c.string_at(e.ram,262144)
    w,h,p=struct.unpack('<III',c.string_at(e.iw+0x5dc0,12))
    p-=0x2000000
    if not (15<w<512 and 14<h<512 and 0<=p<=len(r)-2*w*h):raise ValueError('地图尚未就绪')
    x,y=s['x'],s['y']
    kinds=tile_kinds(e,r)
    ground={}
    actors={}
    for i in range(1,16):
        a=0x37350+i*36
        if r[a]&1 and not r[a+1]&32:
            u,v=struct.unpack_from('<hh',r,a+16)
            actors[u-7,v-7]=r[a+8]
    left,top=max(0,x-8),max(0,y-6)
    symbols={0x38:'>',0x39:'<',0x3a:'^',0x3b:'v',0x10:'~',0x69:'D'}
    rows=[]
    counters=set()
    heights=[]
    for j in range(top,min(y+7,h-14)):
        line=''
        heights.append([])
        for i in range(left,min(x+9,w-15)):
            tile=read(r,p+2*((j+7)*w+i+7),'H')
            heights[-1].append(tile>>12)
            wall=tile&3072
            kind=kinds.get(tile&1023)
            if wall and kind==0x80:counters.add((i,j))
            symbol=symbols.get(kind)
            if not symbol:symbol='#' if wall else 'G' if kind==2 else '.'
            ground[i,j]=(symbol,tile>>12)
            line+='@' if (i,j)==(x,y) else 'N' if (i,j) in actors else symbol
        rows.append(line)
    visible={pos:ident for pos,ident in actors.items()
             if top<=pos[1]<top+len(rows) and left<=pos[0]<left+len(rows[pos[1]-top])}
    return dict(ground=ground,counters=sorted(counters),actors=visible,objects=list(visible),heights=heights,exits=exits(e,dict(origin=[left,top],rows=rows)),origin=[left,top],rows=rows,legend='@自己 N人物或物体 #碰撞 .可能可走 G草丛 ~水面 D门 ^v<>跳台方向')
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



