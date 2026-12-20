"""Rebuildable adventure log; observations never press keys."""
import json
def memories(folder):
    events=[]
    areas=set()
    badges=set()
    old={}
    battle=None
    with (folder/'events.jsonl').open(encoding='utf8') as f:
        for line in f:
            rec=json.loads(line)
            s=rec['state']
            op=rec['action']['op']
            def add(kind,text):
                events.append(dict(frame=s['frame'],map=s.get('map'),kind=kind,text=text))
            if op=='load':
                old={}
                battle=None
                add('restore','恢复存档，之前事件属于历史进度')
            if s.get('scene')=='battle' and s.get('battle'):
                b=s['battle']
                if b.get('phase')=='指令' and not battle and b['player']['name'] in [x['name'] for x in s.get('party',[])]:
                    battle={'enemy':b['opponent']['name'],'owned':len(s['party'])}
                if battle and s.get('party') and all(x['hp']==0 for x in s['party']):
                    battle['lost']=True
            if s.get('scene') not in ('field','dialogue','choice'):continue
            m=s.get('map')
            if m and m not in areas:
                areas.add(m)
                add('discovery',f"首次记录地图 {m}，位置 ({s.get('x')}, {s.get('y')})")
            party=s.get('party',[])
            if battle:
                if battle.get('lost'):add('defeat','全队失去战斗能力，对战起始对手为'+battle['enemy'])
                else:add('encounter','结束对战，起始对手为'+battle['enemy'])
                battle=None
            for mon in party:
                name=mon['name']
                if name not in old:add('team',f"队伍出现 {name} Lv.{mon['level']}")
                elif mon['level']>old[name]:add('level',f"{name} 升至 Lv.{mon['level']}")
            if party:old={x['name']:x['level'] for x in party}
            for phrase in s.get('last_text','').replace('\n','').split('。'):
                if '得到了' in phrase and phrase.endswith('徽章') and phrase not in badges:
                    badges.add(phrase)
                    add('badge',phrase)
    return dict(areas=sorted(areas),events=events)

def recall(folder,category=None,note=None):
    p=folder/'plans.jsonl'
    if note:
        if category not in ('fact','hypothesis','guide','task','training','failure'):raise ValueError('分类无效')
        with p.open('a',encoding='utf8') as f:
            print(json.dumps(dict(category=category,note=note),ensure_ascii=False),file=f)
    data=memories(folder)
    plans=[json.loads(line) for line in p.read_text('utf8').splitlines()] if p.exists() else []
    return dict(areas=data['areas'],milestones=[x for x in data['events'] if x['kind'] in ('defeat','badge','restore')],recent=data['events'][-8:],notes=plans[-20:])
