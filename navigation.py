"""Replay known map connections; only issue ordinary directional inputs."""
from collections import deque
from atlas import atlas
from movement import DELTAS, cell, position, route, travel, settle_exit

MAX_STEPS = 24
MAX_LEGS = 3


def waypoint(state, grid, goal, seen):
    """Follow footprints back from a distant goal to the visible grid."""
    if cell(grid, goal) is not None or goal in grid.get('known',{}):
        return goal
    queue = deque([goal])
    visited = {goal}
    while queue:
        x,y = queue.popleft()
        if cell(grid, (x,y)) in ('.','G') and (x,y) not in grid.get('exits', ()):
            try:
                route(state, grid, (x,y))
                return x,y
            except ValueError:
                pass
        for dx,dy in DELTAS.values():
            point = x+dx, y+dy
            if point not in visited and (state['map'], *point) in seen:
                visited.add(point)
                queue.append(point)


def navigate(folder, seen, state, target, refresh, press, interrupted):
    if not isinstance(target, str) or not target:
        raise ValueError('Expected destination map ID')
    steps = 0
    maps = [state['map']]
    def result(reason):
        return dict(state=state, steps=steps, maps=maps, stop=reason,
                    reached=reason=='reached')
    if interrupted():
        return result('interrupted')
    if target == state['map']:
        return result('reached')
    try:
        legs = atlas(folder, state['map'], target, position(state), precise=True)['legs']
    except ValueError:
        return dict(result('no_route'),reason='no_recorded_path',
                    hint='尚无连通的实走记录。手动走过出口后可再次导航。')
    visited = set()
    for leg in legs[:MAX_LEGS]:
        goal = tuple(leg['approach'])
        while position(state) != goal:
            if interrupted():
                return result('interrupted')
            if steps >= MAX_STEPS:
                return result('limit')
            mark = (state['map'], position(state), goal)
            if mark in visited:
                return result('stalled')
            visited.add(mark)
            grid = refresh(state)
            point = waypoint(state, grid, goal, seen)
            if point is None:
                return dict(result('no_route'),reason='unreachable_approach',approach=goal)
            segment = travel(state, grid, point, False, refresh, press, interrupted,
                             limit=min(12, MAX_STEPS-steps))
            steps += len(segment['attempted'])
            state = segment['state']
            if segment['stop'] not in ('reached','limit'):
                return result(segment['stop'])
        if interrupted():
            return result('interrupted')
        if steps >= MAX_STEPS:
            return result('limit')
        key = leg['key']
        dx,dy = DELTAS[key]
        grid = refresh(state)
        if cell(grid, (goal[0]+dx, goal[1]+dy)) == 'N':
            return result('blocked')
        before = state
        state = press(key, 11, 18)
        steps += 1
        state = settle_exit(before, state, press, interrupted, leg['destination'])
        if state.get('map') and state['map'] != maps[-1]:
            maps.append(state['map'])
        if interrupted():
            return result('interrupted')
        if state.get('scene')!='field':
            return result(state.get('scene','unknown'))
        if state['map'] != leg['destination']:
            return result('blocked' if state['map']==leg['source'] else 'unexpected_map')
        if state['map']==target:
            return result('reached')
    return result('limit')
