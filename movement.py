"""Local movement using only the current observed grid."""
from collections import deque

DELTAS = {'UP': (0,-1), 'DOWN': (0,1), 'LEFT': (-1,0), 'RIGHT': (1,0)}


def position(state):
    return state.get('x'), state.get('y')


def cell(grid, point):
    left, top = grid['origin']
    x, y = point[0]-left, point[1]-top
    rows = grid['rows']
    if 0 <= y < len(rows) and 0 <= x < len(rows[y]):
        return rows[y][x]


def can_face(grid,point,target,dx,dy):
    return point==target or (point in grid.get('counters',()) and
            target in grid.get('actors',{}) and (point[0]+dx,point[1]+dy)==target)


def route(state, grid, target, approach=False, blocked=(), avoid_grass=False):
    allowed = ('.',) if avoid_grass else ('.','G')
    if cell(grid, target) is None:
        raise ValueError('Target outside local view')
    start = position(state)
    left, top = grid['origin']
    heights = grid.get('heights')
    exits = set(map(tuple, grid.get('exits', [])))
    queue = deque([(start, [])])
    seen = {start}
    while queue:
        (x,y), path = queue.popleft()
        if not approach and (x,y) == target:
            return path
        for key, (dx,dy) in DELTAS.items():
            point = x+dx, y+dy
            if approach and can_face(grid,point,target,dx,dy):
                return path
            if point in seen or (x,y,key) in blocked or cell(grid, point) not in allowed:
                continue
            if point in exits and (approach or point != target):
                continue
            if heights:
                a,b = heights[y-top][x-left], heights[y+dy-top][x+dx-left]
                if a != b and a not in (0,15) and b not in (0,15):
                    continue
            seen.add(point)
            queue.append((point, path+[key]))
    raise ValueError('No local route')


def settle_exit(before, state, press, interrupted, destination=None):
    # Warp activation lags behind the coordinate update. Let the scripted
    # arrival step finish, but never send a direction or confirm a prompt.
    settled = 0
    for _ in range(10):
        if interrupted() or state.get('scene') not in ('field','special','intro_or_transition'):
            break
        if state.get('scene') == 'field' and state.get('map') != before['map']:
            if destination and state['map'] != destination:
                break
            if settled >= 48:
                break
            settled += 12
        state = press('', 12, 0)
    if state.get('last_text') == before.get('last_text'):
        state = {k:v for k,v in state.items() if k!='new_text'}
    return state


def travel(state, grid, target, approach, refresh, press, interrupted, limit=12, avoid_grass=False):
    origin = state['map']
    attempted = []
    blocked = set()
    retried = False
    actor = grid.get('actors', {}).get(target)
    def result(stop):
        return dict(state=state, attempted=attempted, reached=stop=='reached', stop=stop)

    while True:
        if interrupted():
            return result('interrupted')
        if state.get('scene') != 'field':
            return result(state.get('scene','unknown'))
        if state.get('map') != origin:
            return result('map_changed')
        if actor is not None and grid.get('actors', {}).get(target) != actor:
            return result('target_moved')
        try:
            path = route(state, grid, target, approach, blocked, avoid_grass)
        except ValueError:
            if blocked and not retried and len(attempted)<limit:
                retried = True
                before = state
                state = press('', 18, 0)
                if interrupted():return result('interrupted')
                if state.get('scene')!='field':return result(state.get('scene','unknown'))
                if state.get('map')!=origin:return result('map_changed')
                if state.get('last_text')!=before.get('last_text') or state.get('script_idle') is False:
                    return result('event')
                if position(state)!=position(before):return result('displaced')
                grid = refresh(state)
                blocked.clear()
                continue
            return result('blocked' if blocked else 'no_route')
        x,y = position(state)
        if not path:
            if not approach:
                return result('reached')
            key = next(k for k,(dx,dy) in DELTAS.items() if can_face(grid,(x+dx,y+dy),target,dx,dy))
            if state.get('facing') == key:
                return result('reached')
        else:
            key = path[0]
        if len(attempted) >= limit:
            return result('limit')
        before = state
        state = press(key, 11 if path else 1, 18)
        attempted.append(key)
        dx,dy = DELTAS[key]
        expected = (x+dx,y+dy) if path else (x,y)
        if (path and expected in grid.get('exits', []) and
                (position(state)==expected or state.get('scene')=='special' or state.get('map')!=origin)):
            state = settle_exit(before, state, press, interrupted)
            if (not interrupted() and not approach and expected == target
                    and state.get('map') not in (None,origin)
                    and state.get('scene') in ('field','dialogue','choice')):
                stop = 'map_changed' if state['scene']=='field' else state['scene']
                return dict(state=state, attempted=attempted, reached=True,
                            transitioned=True, stop=stop)
        if interrupted():
            return result('interrupted')
        if state.get('scene') != 'field':
            return result(state.get('scene','unknown'))
        if state.get('map') != origin:
            return result('map_changed')
        if state.get('last_text') != before.get('last_text'):
            return result('event')
        if path and position(state)==(x,y):
            blocked.add((x,y,key))
        elif position(state) != expected:
            return result('displaced')
        elif not path and state.get('facing') != key:
            return result('blocked')
        grid = refresh(state)
