"""Conservative directed routes from completed movement observations."""
from collections import deque
import json
DIRECTIONS={'UP','DOWN','LEFT','RIGHT'}
def transitions(file):
    prev=direction=None
    with file.open(encoding='utf8') as stream:
        for line in stream:
            entry=json.loads(line)
            a,s=entry['action'],entry['state']
            if a['op'] in ('load','boot') or s.get('scene') in ('battle','dialogue','choice'):
                prev=direction=None
            if a['op']=='press' and a.get('key'):
                direction=a['key'] if a['key'] in DIRECTIONS else None
            if s.get('scene')!='field' or 'map' not in s:continue
            if prev and prev['map']!=s['map']:
                if direction and 0<s['frame']-prev['frame']<=320:
                    yield dict(source=prev['map'],destination=s['map'],approach=[prev['x'],prev['y']],
                               key=direction,arrival=[s['x'],s['y']],frame=s['frame'])
                direction=None
            prev=s

def atlas(folder,source,target=None,position=None):
    patches=regions(folder)
    graph={}
    def node(m,xy):
        key=(m,*xy)
        return patches.get(key,key)
    for edge in transitions(folder/'events.jsonl'):
        start=node(edge['source'],edge['approach'])
        end=node(edge['destination'],edge['arrival'])
        graph.setdefault(start,{})[end]=edge
    if not target:return dict(observed=[edge for exits in graph.values() for edge in exits.values()])
    if position is None:raise ValueError('需要起点坐标')
    start=node(source,position)
    queue=deque([(start,[])])
    visited={start}
    while queue:
        loc,path=queue.popleft()
        if loc[0]==target:return dict(legs=path)
        for nxt,edge in graph.get(loc,{}).items():
            if nxt not in visited:
                visited.add(nxt)
                queue.append((nxt,path+[edge]))
    raise ValueError('已记录的足迹不足以连接两地')

def regions(folder):
    """Separate disconnected patches of one map using recorded footsteps."""
    links={}
    def root(p):
        while links[p]!=p:
            links[p]=links[links[p]]
            p=links[p]
        return p
    path=folder/'map.jsonl'
    if path.exists():
        for line in path.read_text().splitlines():
            m,x,y=json.loads(line)
            p=(m,x,y)
            links[p]=p
            for n in ((m,x+1,y),(m,x-1,y),(m,x,y+1),(m,x,y-1)):
                if n in links:links[root(n)]=root(p)
    return {p:root(p) for p in links}
