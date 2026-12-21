"""Bounded party and bag actions. Only send the requested selection."""
from inventory import find_item
from menu_action import select_option


class Stop(Exception):
    pass


def require(condition, reason='changed'):
    if not condition:
        raise Stop(reason)


def resolve(party, member):
    if member in ('#1','#2','#3','#4','#5','#6'):
        index = int(member[1:])-1
        require(index < len(party), 'unknown_member')
        return index
    hits = [i for i,m in enumerate(party) if member and m.get('name') == member]
    require(len(hits)==1, 'ambiguous_member' if hits else 'unknown_member')
    return hits[0]


def perform(state, op, target, member, step, interrupted):
    elapsed = 0
    party = state.get('party', [])
    details=[]
    names = [m.get('name') for m in party]

    def tick(key):
        nonlocal state, elapsed
        require(not interrupted(), 'interrupted')
        state = step(key)
        elapsed += 1
        return state

    def press(key):
        tick(key)
        for _ in range(65 if key=='A' else 12):
            tick('')
        require(not interrupted(), 'interrupted')
        return state

    def choose(label):
        options = state.get('options') or state.get('party_options', [])
        if state.get('scene')=='battle':
            options = state['battle'].get('options', [])
        require(options.count(label)==1, 'unavailable')
        def normalized(v):
            if 'party_options' in v:
                return dict(v, options=[x or '?' for x in v['party_options']])
            return v
        result = select_option(normalized(state), label, lambda k:normalized(press(k)), interrupted)
        require(result['stop']=='sent', result['stop'])

    def point(index, swapping=False):
        for _ in range(8):
            require(state.get('scene')=='party' and (swapping or state.get('ready')), 'not_ready')
            require([m.get('name') for m in state.get('party', [])]==names)
            cursor = state.get('cursor')
            require(type(cursor)==int and 0<=cursor<=7, 'unknown_cursor')
            if cursor==index:
                press('A')
                return
            press('DOWN' if cursor<index else 'UP')
            require(state.get('cursor')!=cursor, 'cursor_mismatch')
        raise Stop('limit')

    def locate(mode):
        require(state.get('scene')=='bag' and state.get('bag_mode')==mode, 'not_ready')
        result = find_item(state, target, tick, interrupted)
        require(result['stop']=='found', result['stop'])
        require(state.get('bag_mode')==mode)
        item = state['items'][state['cursor']]
        require(item.get('count',0)>0 and item.get('id'), 'invalid_item')
        return state['pocket']

    try:
        require(not interrupted(), 'interrupted')
        using = op=='use_item'
        if using or op=='give_item':
            require(isinstance(target,str) and target.strip(), 'missing_item')
        all_members=op=='details' and member is None
        if all_members:require(party,'empty_party')
        if all_members:index=0
        elif using and member is None:index=None
        else:index=resolve(party,member)
        if op=='reorder':
            dest = resolve(party, target)
            require(dest!=index, 'same_member')
        if op=='switch':
            require(party[index]['hp']>0, 'fainted')
        scene = state.get('scene')
        if op=='details':require(scene in ('field','menu','party'),'not_ready')
        if scene=='field':
            if op=='details':require(state.get('script_idle') is not False,'not_ready')
            require(op!='switch', 'not_in_battle')
            press('START')
            require(state.get('scene')=='menu', 'not_ready')
            scene = 'menu'
        if scene in ('battle','menu'):
            if scene=='battle':
                b = state['battle']
                require((using or op=='switch') and not b.get('double') and b.get('phase')=='指令', 'not_ready')
            else:
                require(op!='switch', 'not_in_battle')
            choose('背包' if using else '精灵')
        if using:
            mode = state.get('bag_mode')
            require(mode in (0,1), 'not_ready')
            pocket = locate(mode)
            if pocket=='精灵球':
                require(mode==1 and index is None, 'unexpected_target')
            else:
                require(index is not None, 'missing_member')
                require(pocket in ('道具','树果'), 'unsupported_item')
                # Other consumables (e.g. battle boosts) can act immediately
                # on the lead without ever prompting for the requested member.
                if pocket=='道具':
                    item_id = state['items'][state['cursor']]['id']
                    require(13<=item_id<=41 or item_id in (44,45), 'unsupported_item')
            press('A')
            if state.get('scene')=='bag_actions' and state.get('options',[])[:3]==['查看标签',None,'使用'] and state.get('action_cursor')==0:
                press('DOWN')
            cursor = state.get('action_cursor')
            options = state.get('options', [])
            require(state.get('scene')=='bag_actions' and state.get('bag_mode')==mode
                    and type(cursor)==int and 0<=cursor<len(options) and options[cursor]=='使用',
                    'unknown_action')
            press('A')
            if index is not None:
                require(state.get('scene')=='party', 'check_result')
                point(index)
                if mode==1 and state.get('battle_item_message'):
                    for _ in range(45):
                        if not state.get('battle_item_message'):break
                        tick('')
                    if state.get('battle_item_message'):press('B')
                    for _ in range(90):
                        if state.get('scene')!='special' and not (
                                state.get('scene')=='party' and not state.get('ready')):break
                        tick('')
        else:
            if op=='details':
                require(state.get('scene')=='party','not_ready')
                # The party callback is installed before the fade finishes.
                for _ in range(24):tick('')
            require(state.get('party_mode')==(1 if op=='switch' else 0), 'not_ready')
            point(index)
            require(state.get('scene')=='party_actions' and state.get('cursor')==index)
            if op=='details':
                choose('概况')
                for slot in (range(len(party)) if all_members else [index]):
                    if slot!=index:
                        require(state.get('scene')=='summary' and state.get('ready'))
                        tick('DOWN')
                    for _ in range(120):
                        if (state.get('scene')=='summary' and state.get('ready')
                                and state.get('member_index')==slot):break
                        if state.get('scene') not in ('summary','summary_transition','special','party_actions'):break
                        tick('')
                    mon=state.get('member') or {}
                    require(state.get('scene')=='summary' and state.get('ready')
                            and state.get('member_index')==slot and mon.get('name')==names[slot]
                            and mon.get('level')==party[slot]['level'],'summary_not_ready')
                    details.append(dict(slot=slot+1,name=mon['name'],level=mon['level'],
                                        exp=state['exp'],moves=state['moves']))
            elif op=='switch':
                choose('换上')
            elif op=='reorder':
                choose('换位')
                point(dest, swapping=True)
            else:
                choose('道具')
                require(state.get('scene')=='party_actions' and state.get('cursor')==index)
                choose('给予' if op=='give_item' else '拿出')
                if op=='give_item':
                    locate(2)
                    press('A')
        stop = 'read' if op=='details' else 'sent'
    except Stop as exc:
        stop = str(exc)
    result=dict(state=state, elapsed=elapsed, stop=stop)
    if details:result['details']=details
    return result
