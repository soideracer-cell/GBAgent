"""Plan on observed tiles and recheck each step against the live grid."""
import json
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


class TerrainMemory:
    """Per-command cache of observed ground. Never persist people or the player."""
    def __init__(self,folder,seen):
        self.folder=folder
        self.seen=seen
        self.maps={}
        self.dirty=set()

    def observe(self,state,grid):
        name=state['map']
        if name not in self.maps:
            cells={(x,y):('F',0,False) for m,x,y in self.seen if m==name}
            path=self.folder/f'terrain-{name}.json'
            if path.exists():
                for x,y,symbol,height,exit_tile in json.loads(path.read_text('utf8')):
                    cells[x,y]=(symbol,height,exit_tile)
            self.maps[name]=cells
        cells=self.maps[name]
        exits=set(map(tuple,grid['exits']))
        for point,(symbol,height) in grid['ground'].items():
            value=(symbol,height,point in exits)
            if cells.get(point)!=value:
                cells[point]=value
                self.dirty.add(name)
        grid['known']=cells
        return grid

    def flush(self):
        for name in self.dirty:
            path=self.folder/f'terrain-{name}.json'
            rows=[[*p,*v] for p,v in self.maps[name].items() if v[0]!='F']
            tmp=path.with_suffix('.tmp')
            tmp.write_text(json.dumps(rows,separators=(',',':')),encoding='utf8')
            tmp.replace(path)
        self.dirty.clear()


LEDGES={'v':'DOWN','^':'UP','>':'RIGHT','<':'LEFT'}


def tile(grid,point):
    symbol=cell(grid,point)
    if symbol is None:
        return grid.get('known',{}).get(point,(None,0,False))
    x,y=point
    left,top=grid['origin']
    heights=grid.get('heights')
    height=heights[y-top][x-left] if heights else 0
    return symbol,height,point in grid.get('exits',())


def landing(grid,x,y,key):
    dx,dy=DELTAS[key]
    point=x+dx,y+dy
    if LEDGES.get(tile(grid,point)[0])==key:
        return x+2*dx,y+2*dy
    return point


def route(state, grid, target, approach=False, blocked=(), avoid_grass=False):
    start=position(state)
    goal=tile(grid,target)[0]
    if goal is None:raise ValueError('目标未探索，请先走到已知区域边缘')
    if not approach and start!=target:
        why={'#':'目标有碰撞障碍','N':'目标被人物或物体占据','~':'目标是水面，步行不可达'}
        if goal in LEDGES:raise ValueError('不能停在跳台上，请选择落点')
        if goal in why:raise ValueError(why[goal])
        if avoid_grass and goal in ('G','F'):raise ValueError('避草模式下目标是草丛或地形未确认')
    allowed=('.',) if avoid_grass else ('.','G','F')
    parent={start:None}
    queue=deque([start])
    reasons=set()
    while queue:
        x,y=queue.popleft()
        if ((not approach and (x,y)==target) or
                (approach and any(can_face(grid,(x+dx,y+dy),target,dx,dy)
                                  for dx,dy in DELTAS.values()))):
            path=[]
            point=x,y
            while parent[point]:
                point,key=parent[point]
                path.append(key)
            return path[::-1]
        a=tile(grid,(x,y))[1]
        for key,(dx,dy) in DELTAS.items():
            point=landing(grid,x,y,key)
            if point in parent or (x,y,key) in blocked:continue
            symbol,b,exit_tile=tile(grid,point)
            if symbol=='D' and exit_tile and point==target and not approach and key=='UP' and point==(x,y-1):
                parent[point]=((x,y),key)
                queue.append(point)
                continue
            if symbol not in allowed:
                if symbol=='D':reasons.add('门需从正下方进入')
                if symbol in LEDGES:reasons.add('跳台方向')
                if symbol=='~':reasons.add('水面')
                if symbol=='N':reasons.add('人物或物体')
                if avoid_grass and symbol in ('G','F'):reasons.add('避草限制')
                continue
            if exit_tile and (approach or point!=target):
                reasons.add('非目标出口')
                continue
            if point==(x+dx,y+dy) and a!=b and a not in (0,15) and b not in (0,15):
                reasons.add('高度差')
                continue
            parent[point]=((x,y),key)
            queue.append(point)
    detail='、'.join(sorted(reasons)) or '障碍或未探索区域'
    raise ValueError('已知区域内无路，搜索中遇到'+detail)


def stride_input(start,key,hold,budget,step,landed,interrupted):
    """Bound one directional input by actual displacement and landing."""
    current=start
    held=elapsed=0
    moving=False
    while elapsed<budget and not interrupted():
        button=key if not moving and held<hold else ''
        held+=bool(button)
        current=step(button)
        elapsed+=1
        if current.get('scene')!='field' or current.get('map')!=start['map']:break
        if current.get('warping') or current.get('script_idle') is False:break
        moving=moving or position(current)!=position(start)
        if moving and landed():
            # Let the field check for encounters before issuing another direction.
            if elapsed<budget and not interrupted():
                step('')
                elapsed+=1
            break
    return held,elapsed-held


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


def travel(state, grid, target, approach, refresh, press, interrupted, limit=48, avoid_grass=False):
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
        if state.get('script_idle') is False:return result('event')
        if actor is not None and grid.get('actors', {}).get(target) != actor:
            return result('target_moved')
        try:
            path = route(state, grid, target, approach, blocked, avoid_grass)
        except ValueError as err:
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
            return dict(result('blocked' if blocked else 'no_route'),reason=str(err))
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
        expected=landing(grid,x,y,key) if path else (x,y)
        jump=abs(expected[0]-x)+abs(expected[1]-y)==2
        state=press(key,11 if path else 1,34 if jump else 18)
        attempted.append(key)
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
        if state.get('script_idle') is False or state.get('last_text') != before.get('last_text'):
            return result('event')
        if path and position(state)==(x,y):
            blocked.add((x,y,key))
        elif position(state) != expected:
            return result('displaced')
        elif not path and state.get('facing') != key:
            return result('blocked')
        grid = refresh(state)
