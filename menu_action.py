"""Select a named item only in a known vertical menu."""


def select_option(initial, target, press, interrupted):
    scene = initial.get('scene')
    if scene=='bag' and target=='合上背包':
        if interrupted():return dict(state=initial,moves=0,stop='interrupted')
        if not (initial.get('ready') and initial.get('stable',True)
                and initial.get('bag_mode') in (0,1)
                and any(item.get('name')==target for item in initial.get('items',[]))):
            return dict(state=initial,moves=0,stop='not_ready')
        after=press('B')
        stop='interrupted' if interrupted() else 'unchanged' if after.get('scene')=='bag' else 'sent'
        return dict(state=after,moves=0,stop=stop)
    if scene=='box_actions' and target=='放生':
        raise ValueError('放生需要在游戏画面中手动操作')
    if scene in ('storage','box_destination','box_jump'):
        from storage import select_storage
        return select_storage(initial,target,press,interrupted)
    if scene=='battle':
        from battle_actions import select_battle
        return select_battle(initial, target, press, interrupted)
    if scene=='shop_buy' and initial.get('confirm')==['是','否']:
        def choice(v):
            if v.get('scene')=='shop_buy' and v.get('confirm')==initial['confirm']:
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
        if scene=='box_actions' and any(state.get(k)!=initial.get(k) for k in ('mode','box','slot','selected')):
            return dict(state=state,moves=moves,stop='changed')
        if state.get(cursor_field) != cursor:
            return dict(state=state, moves=moves, stop='cursor_mismatch')
    if interrupted():
        return dict(state=state, moves=moves, stop='interrupted')
    state = press('A')
    stop = 'interrupted' if interrupted() else 'sent'
    return dict(state=state, moves=moves, stop=stop)
