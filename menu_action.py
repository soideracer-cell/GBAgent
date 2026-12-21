"""Select a named item only in a known vertical menu."""


def select_option(initial, target, press, interrupted):
    scene = initial.get('scene')
    if scene=='bag' and target=='合上背包':
        if interrupted():return dict(state=initial,moves=0,stop='interrupted')
        if not (initial.get('ready') and initial.get('stable',True)
                and initial.get('bag_mode') in (0,1,3)
                and any(item.get('name')==target for item in initial.get('items',[]))):
            return dict(state=initial,moves=0,stop='not_ready')
        after=press('B')
        stop='interrupted' if interrupted() else 'unchanged' if after.get('scene')=='bag' else 'sent'
        return dict(state=after,moves=0,stop=stop)
    if scene in ('bag','bag_actions','shop_buy') and not initial.get('confirm'):
        return select_inventory(initial,target,press,interrupted)
    if scene=='box_actions' and target=='放生':
        raise ValueError('放生需要在游戏画面中手动操作')
    if scene in ('storage','box_destination','box_jump'):
        from storage import select_storage
        return select_storage(initial,target,press,interrupted)
    if scene=='battle':
        from battle_actions import select_battle
        return select_battle(initial, target, press, interrupted)
    if (scene=='shop_buy' or (scene=='bag' and initial.get('trade')=='sell')) and initial.get('confirm')==['是','否']:
        def choice(v):
            if (v.get('scene')==scene and v.get('confirm')==initial['confirm']
                    and all(v.get(k)==initial.get(k) for k in ('trade','prompt','items','cursor','money'))):
                return dict(v,scene='choice',cursor=v.get('confirm_cursor'),options=v['confirm'])
            return v
        latest=initial
        def send(key):
            nonlocal latest
            latest=press(key)
            return choice(latest)
        result=select_option(choice(initial),target,send,interrupted)
        return dict(result,state=latest)
    if scene=='shop' and target=='离开':
        if interrupted():
            return dict(state=initial,moves=0,stop='interrupted')
        after=press('B')
        stop='interrupted' if interrupted() else ('unchanged' if after.get('scene')=='shop' else 'sent')
        return dict(state=after,moves=0,stop=stop)
    options = initial.get('options', [])
    cursor_field = 'action_cursor' if scene=='party_actions' else 'cursor'
    cursor = initial.get(cursor_field)
    if scene not in ('menu', 'shop', 'main_menu', 'choice', 'pc', 'pc_items', 'party_actions', 'terminal', 'storage_menu', 'box_actions', 'box_exit', 'box_header') or not 1 <= len(options) <= 12:
        raise ValueError('Open a supported vertical menu first')
    if not isinstance(target, str) or not target or options.count(target) != 1:
        raise ValueError('Expected one of: ' + ', '.join(options))
    if type(cursor) is not int or not 0 <= cursor < len(options):
        raise ValueError('Unknown cursor')
    goal = options.index(target)
    state = initial
    moves = 0
    while cursor != goal:
        if interrupted():
            return dict(state=state, moves=moves, stop='interrupted')
        delta = 1 if cursor < goal else -1
        state = press('DOWN' if delta > 0 else 'UP')
        moves += 1
        cursor += delta
        if interrupted():
            return dict(state=state, moves=moves, stop='interrupted')
        if (state.get('scene') != scene or state.get('options') != options
                or state.get('prompt') != initial.get('prompt')):
            return dict(state=state, moves=moves, stop='changed')
        if scene=='box_actions' and any(state.get(k)!=initial.get(k) for k in ('mode','box','slot','selected','holding')):
            return dict(state=state,moves=moves,stop='changed')
        if state.get(cursor_field) != cursor:
            return dict(state=state, moves=moves, stop='cursor_mismatch')
    if interrupted():
        return dict(state=state, moves=moves, stop='interrupted')
    state = press('A')
    stop = 'interrupted' if interrupted() else 'sent'
    return dict(state=state, moves=moves, stop=stop)


def select_inventory(initial,target,press,interrupted):
    """Choose one visible list entry, action or quantity. Never chain confirmations."""
    state = initial
    scene = initial['scene']
    moves = 0
    def result(stop):
        return dict(state=state,moves=moves,stop=stop)
    if not isinstance(target,str) or not target or initial.get('text_box') or initial.get('stable') is False:
        return result('not_ready')
    selling = scene=='bag' and initial.get('trade')=='sell' and initial.get('bag_mode')==3
    if scene=='bag' and not (selling and 'quantity' in initial) and (
            not initial.get('ready') or initial.get('bag_mode') not in (0,1,3)):
        return result('not_ready')
    columns = 1
    field = 'cursor'
    if (selling or scene=='shop_buy') and 'quantity' in initial:
        if not target.isdecimal() or not 1<=int(target)<=99:
            raise ValueError('请输入交易数量 1–99')
        field = 'quantity'
        goal = int(target)
        options = range(100)
        if selling:
            index = initial.get('cursor')
            items = initial.get('items',[])
            if type(index)!=int or not 0<=index<len(items):return result('not_ready')
            if goal>items[index].get('count',0):raise ValueError('出售数量超过持有数量')
    else:
        if scene=='bag_actions':
            field = 'action_cursor'
            columns = initial.get('columns')
            options = initial.get('options',[])
            if columns not in (1,2) or target not in ('使用','取消','给予','查看标签'):
                raise ValueError('请核对操作菜单，丢弃需手动操作')
        else:
            options = [i.get('name') for i in initial.get('items',[])]
        if options.count(target)!=1:
            raise ValueError('当前列表中没有唯一匹配项')
        goal = options.index(target)
    cursor = initial.get(field)
    if type(cursor)!=int or not 0<=cursor<len(options) or (field=='quantity' and not cursor):
        return result('not_ready')
    guard = ['scene','pocket','bag_mode','items','options','columns','text_box','confirm','ready']
    if field!='cursor':guard.append('cursor')
    if field!='quantity':guard.append('quantity')
    while cursor!=goal:
        if interrupted():return result('interrupted')
        if cursor//columns==goal//columns:
            delta = 1 if cursor<goal else -1
            key = 'RIGHT' if delta>0 else 'LEFT'
        else:
            delta = columns if cursor<goal else -columns
            key = 'DOWN' if delta>0 else 'UP'
            if field=='quantity':key = 'UP' if delta>0 else 'DOWN'
        if not 0<=cursor+delta<len(options) or options[cursor+delta] is None:
            return result('unsupported')
        state = press(key)
        moves += 1
        if interrupted():return result('interrupted')
        if state.get('stable') is False or any(state.get(k)!=initial.get(k) for k in guard):
            return result('changed')
        cursor += delta
        if state.get(field)!=cursor:return result('cursor_mismatch')
    if interrupted():return result('interrupted')
    state = press('A')
    return result('interrupted' if interrupted() else 'sent')
