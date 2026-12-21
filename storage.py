"""EX+ DP Pokémon Center terminal and storage UI, using visible UI data."""
from struct import unpack_from
from emerald import chinese

MODES=['取出精灵','存放精灵','整理精灵','整理道具']
BOX_COUNT=14
SLOTS=30


def pointer(data,offset):
    return unpack_from('<I',data,offset)[0]-0x2000000


def storage_view(r,iw,s,tasks,cb):
    cursor=r[0x3cd92]
    if cb==0x8085e5d:
        if 0x80e2059 in tasks and r[0x3cd94]==2 and cursor<3:
            personal=chinese(r[0x21fc4:0x21fe4])
            if personal.endswith('的电脑'):
                s.update(scene='terminal',options=['某人的电脑',personal,'注销'],cursor=cursor)
                return True
        if 0x80c7269 in tasks:
            s.update(scene='storage_menu')
            task=next(j for j in range(0x5e00,0x6080,40) if iw[j+4] and unpack_from('<I',iw,j)[0]==0x80c7269)
            if iw[task+8]==3 and cursor==0 and len(s.get('party',[]))==6:
                s.update(scene='storage_message',last_text='持有精灵满了！')
            elif iw[task+8]==2 and cursor<5 and r[0x3cd94]==4:
                s.update(options=MODES+['再见'],cursor=cursor)
            return True
    if cb!=0x80c7d55:return False
    s.update(scene='storage',ready=False)
    base=pointer(r,0x39d08)
    data=pointer(iw,0x5d94)
    names=data+4+BOX_COUNT*SLOTS*80
    if not (0<=base<=len(r)-0xd00 and 0<=data and names+BOX_COUNT*9<=len(r)):return True
    phase,mode=r[base:base+2]
    area,index=r[0x39d78:0x39d7a]
    box=r[data]
    if box>=BOX_COUNT or mode>=len(MODES):return True
    if tasks.intersection((0x80c8d79,0x80c99d9)) and phase==1:
        dialog=pointer(r,0x39d04)
        if not 0<=dialog<len(r)-0x244 or r[dialog+0x244]>=BOX_COUNT:return True
        box=r[dialog+0x244]
        if 0x80c99d9 in tasks:
            s.update(scene='box_jump',prompt='要移动去哪个箱子？',ready=True)
        else:
            s.update(scene='box_destination',prompt='要寄存在哪个箱子里？',ready=True)
    start=data+4+box*SLOTS*80
    occupants=[]
    for slot in range(SLOTS):
        pos=start+slot*80
        if r[pos+19]&2:
            occupants.append(dict(slot=slot+1,name=chinese(r[pos+8:pos+18])))
    s.update(mode=MODES[mode],box=box+1,box_name=chinese(r[names+9*box:names+9*box+9]),
             occupants=occupants,area={0:'box',1:'party',2:'header',3:'buttons'}.get(area,'other'),
             slot=index+1)
    if mode==2:
        # The panel follows the carried member, not the occupied cell underneath.
        s.update(holding=bool(r[0x39d7a]),quick=bool(r[0x39d7d]))
    if area not in (0,1):s.pop('slot')
    elif area==1 and index==6:s.update(area='cancel',slot=None)
    # The selected Pokémon panel retains its old level on empty cells.
    level=r[base+0xcec]
    if area in (0,1) and unpack_from('<H',r,base+0xce4)[0] and 1<=level<=100:
        name=chinese(r[base+0xcee:base+0xcf8])
        if name:
            s.update(selected=dict(name=name,level=level))
            if area==0 and not s.get('holding'):
                for mon in occupants:
                    if mon['slot']==index+1 and mon['name']==name:mon['level']=level
    if s['scene'] in ('box_destination','box_jump'):return True
    if 0x80c82ad in tasks and phase==0:
        s.update(ready=True)
    elif 0x80c8865 in tasks and phase==2 and mode in (0,1) and area==mode and r[0x3cd94]==4 and cursor<5:
        s.update(scene='box_actions',ready=True,cursor=cursor,
                 options=['取出' if mode==0 else '存放','概况','标记','放生','取消'])
    elif (0x80c8865 in tasks and phase==2 and mode==2 and area==0
          and r[0x3cd94]==5 and cursor<6 and 0<=index<SLOTS):
        occupied=any(m['slot']==index+1 for m in occupants)
        if occupied or s['holding']:
            first=('换上' if occupied else '放置') if s['holding'] else '移动'
            s.update(scene='box_actions',ready=True,cursor=cursor,
                     options=[first,'概况','取出','标记','放生','取消'])
    elif 0x80c972d in tasks and area==2 and r[0x3cd94]==3 and cursor<4:
        s.update(scene='box_header',ready=True,cursor=cursor,options=['跳至','壁纸','名字','取消'])
    elif 0x80c9d1d in tasks and phase==2 and r[0x3cd94]==1 and cursor<2:
        s.update(scene='box_exit',ready=True,prompt='继续操作盒子吗？',cursor=cursor,options=['是','否'])
    return True


def direction(current,goal,party=False):
    if party:
        delta=1 if current<goal else -1
        return ('DOWN' if delta>0 else 'UP'),delta
    if (current-1)//6!=(goal-1)//6:
        delta=6 if current<goal else -6
        return ('DOWN' if delta>0 else 'UP'),delta
    delta=1 if current<goal else -1
    return ('RIGHT' if delta>0 else 'LEFT'),delta


def change_box(state,goal,press,interrupted):
    # Move through the header without opening its rename/wallpaper menu.
    moves=0
    holding=state.get('holding')
    def result(stop):
        return dict(state=state,moves=moves,stop=stop)
    while moves<BOX_COUNT+7:
        if interrupted():return result('interrupted')
        if (state.get('scene')!='storage' or not state.get('ready') or
                state.get('mode')!=MODES[2] or state.get('holding')!=holding):
            return result('changed')
        box=state['box']
        if state.get('area')=='box':
            if box==goal:return result('reached')
            key='UP'
        elif state.get('area')=='header':
            key='DOWN' if box==goal else 'RIGHT' if box<goal else 'LEFT'
        else:return result('not_ready')
        state=press(key)
        moves+=1
        if interrupted():return result('interrupted')
        if state.get('box')!=box+{'LEFT':-1,'RIGHT':1}.get(key,0):
            return result('cursor_mismatch')
        if key=='DOWN' and state.get('area')!='box':return result('changed')
    return result('limit')


def select_storage(initial,target,press,interrupted):
    state=initial
    moves=0
    def result(reason):
        return dict(state=state,moves=moves,stop=reason)

    scene=state['scene']
    if not state.get('ready'):return result('not_ready')
    if scene=='storage':
        organize=state['mode']==MODES[2]
        if organize and target in [f'盒子{i+1}' for i in range(BOX_COUNT)]:
            return change_box(state,int(target[2:]),press,interrupted)
        if organize and state.get('quick'):return result('quick_mode')
        party=state['mode']=='存放精灵' and state['area']=='party'
        if not party and not (state['mode'] in (MODES[0],MODES[2]) and state['area']=='box'):
            return result('not_ready')
        entries=([dict(m,slot=i+1) for i,m in enumerate(state['party'])] if party else state['occupants'])
        hits=[m for m in entries if target in (m['name'],'#'+str(m['slot']))]
        if organize and state.get('holding'):
            if target not in [f'#{i+1}' for i in range(SLOTS)]:
                raise ValueError('手持精灵时请用 #1 到 #30 指定位置')
            hits=[dict(slot=int(target[1:]))]
        if len(hits)!=1:return result('ambiguous_member' if hits else 'unknown_member')
        goal=hits[0]['slot']
        field='slot'
        identity=('scene','area','mode','box','holding','quick')
    else:
        if target not in [f'盒子{i+1}' for i in range(BOX_COUNT)]:
            raise ValueError('请指定盒子编号，例如 盒子1')
        goal=int(target[2:])
        field='box'
        identity=('scene','mode','slot','prompt','selected')
    while moves<BOX_COUNT:
        if interrupted():return result('interrupted')
        if not state.get('ready') or any(state.get(k)!=initial.get(k) for k in identity):
            return result('changed')
        current=state[field]
        if current==goal:
            if scene=='box_destination':
                if state['mode']!='存放精灵':return result('changed')
                if len(state['occupants'])>=SLOTS:return result('full')
            if scene=='storage' and state.get('holding'):
                if not initial.get('selected') or state.get('selected')!=initial.get('selected'):
                    return result('changed')
            elif scene=='storage' and (state.get('selected') or {}).get('name')!=hits[0]['name']:
                return result('changed')
            state=press('A')
            return result('interrupted' if interrupted() else 'sent')
        if field=='box':
            key,delta=('RIGHT',1) if current<goal else ('LEFT',-1)
        else:
            key,delta=direction(current,goal,party)
        state=press(key)
        moves+=1
        if interrupted():return result('interrupted')
        if state.get(field)!=current+delta:return result('cursor_mismatch')
    return result('limit')


def scan_box(state,step,interrupted):
    """Read levels from the hover panel. Only use directions inside the grid."""
    from team_actions import Stop,require
    elapsed=0
    rows=[]
    start=state.get('slot')
    box=state.get('box')

    def check():
        require(not interrupted(),'interrupted')
        require(state.get('scene')=='storage' and state.get('area')=='box'
                and state.get('box')==box and state.get('ready') and not state.get('holding')
                and 1<=state.get('slot',0)<=SLOTS,'not_ready')

    def go(slot):
        nonlocal state,elapsed
        for _ in range(10):
            check()
            current=state['slot']
            if current==slot:return
            key,delta=direction(current,slot)
            for frame in range(18):
                require(not interrupted(),'interrupted')
                state=step(key if frame==0 else '')
                elapsed+=1
                require(state.get('scene')=='storage' and state.get('box')==box,'changed')
                # An empty cell can report ready before a repeated key is accepted.
                if frame>=10 and state.get('ready'):break
            check()
            require(state['slot']==current+delta,'cursor_mismatch')
        raise Stop('limit')

    try:
        check()
        for entry in state['occupants']:
            go(entry['slot'])
            selected=state.get('selected') or {}
            require(selected.get('name')==entry['name'],'changed')
            rows.append(dict(entry,level=selected['level']))
        go(start)
        stop='read'
    except Stop as exc:
        stop=str(exc)
    return dict(state=state,elapsed=elapsed,stop=stop,box=box,entries=rows)
