"""Conservative directed routes from completed movement observations."""
from collections import deque
import json
DIRECTIONS={'UP','DOWN','LEFT','RIGHT'}
def transitions(file, precise=False):
    prev=direction=departure=None
    with file.open(encoding='utf8') as stream:
        for line in stream:
            entry=json.loads(line)
            a,s=entry['action'],entry['state']
            if a['op'] in ('load','boot') or s.get('scene') in ('battle','encounter','dialogue','choice'):
                prev=direction=departure=None
            if a['op'] not in ('press','observe','inspect','screenshot') and precise:
                direction=departure=None
            if a['op']=='press' and a.get('key'):
                direction=a['key'] if a['key'] in DIRECTIONS else None
                departure=a.get('depart')
                if precise and int(a.get('frames',6)) > 11:
                    direction=departure=None
                if direction and departure and len(departure)==4:
                    prev=dict(map=departure[0],x=departure[1],y=departure[2],frame=departure[3])
            if s.get('scene')!='field' or 'map' not in s:continue
            if prev and prev['map']!=s['map']:
                verified=(departure and len(departure)==4 and departure[0]==prev['map']
                          and 0<s['frame']-departure[3]<=320)
                if direction and (not precise or verified) and 0<s['frame']-prev['frame']<=320:
                    approach=departure[1:3] if departure and departure[0]==prev['map'] else [prev['x'],prev['y']]
                    yield dict(source=prev['map'],destination=s['map'],approach=approach,
                               key=direction,arrival=[s['x'],s['y']],frame=s['frame'])
                direction=None
            prev=s

def atlas(folder,source,target=None,position=None,precise=False,return_exits=None):
    patches=regions(folder)
    graph={}
    def node(m,xy):
        key=(m,*xy)
        return patches.get(key,key)
    candidates={}
    for edge in transitions(folder/'events.jsonl',precise):
        start=node(edge['source'],edge['approach'])
        end=node(edge['destination'],edge['arrival'])
        graph.setdefault(start,{})[end]=edge
        if (return_exits and precise and edge['destination']==source
                and edge['key']=='UP' and tuple(edge['arrival']) in return_exits):
            candidates.setdefault(end,{})[start]=edge
    # Only infer the first leg back through a recorded entrance. Never persist
    # a reverse edge until ordinary input actually traverses it.
    for inside,entries in candidates.items():
        if len(entries)!=1:continue
        outside,entry=next(iter(entries.items()))
        exits=graph.setdefault(inside,{})
        if outside in exits or any(e['approach']==entry['arrival'] for e in exits.values()):continue
        exits[outside]=dict(source=source,destination=entry['source'],key='DOWN',
                            approach=entry['arrival'],arrival=entry['approach'],inferred=True)
    if not target and not precise:return dict(observed=[edge for exits in graph.values() for edge in exits.values()])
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
    if target is None:
        return dict(current=source,reachable=sorted({loc[0] for loc in visited}-{source}))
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
