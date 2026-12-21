"""Per-profile adventure history. Replay once, then consume completed actions."""
import json
import re
import time
from collections import Counter, defaultdict
from threading import RLock

TASKS = ('goal', 'plan', 'task', 'promise')
NOTES = ('fact', 'hypothesis', 'guide', 'training', 'failure', 'review', 'diary')
CHANGES = ('update', 'done', 'abandon', 'reopen')
NOTE_CHANGES = ('edit','delete')
MILESTONES = {'defeat', 'badge', 'restore', 'team', 'evolution', 'victory', 'capture'}
TRAINER = re.compile(r'与([^。！？]{1,24})的对战开始')
MOVE = re.compile(r'([^。！？]{1,20}?)使用(?:了)?([^。！？]{1,16})[！!。]')


def records(path):
    if path.exists():
        with path.open(encoding='utf-8-sig') as stream:
            for line in stream:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    yield None
                else:
                    yield row if isinstance(row, dict) else None


class Commentary:
    """Short public remarks, separate from game dialogue and long-term memory."""
    limit = 6

    @staticmethod
    def clean(text):
        if not isinstance(text,str):
            raise ValueError('解说需要文字')
        line = ' '.join(text.split())
        if not 1<=len(line)<=120 or any(ord(c)<32 for c in line):
            raise ValueError('解说限 1–120 字')
        line.encode('utf8')
        return line

    def __init__(self,folder):
        self.path = folder/'commentary.json'
        self.lines = []
        try:
            saved = json.loads(self.path.read_text('utf8'))
            if isinstance(saved,list):
                for row in saved[-self.limit:]:
                    if isinstance(row,dict) and type(row.get('time')) is int:
                        self.lines.append(dict(time=row['time'],text=self.clean(row.get('text'))))
        except (OSError,ValueError):
            pass  # Optional spectator data must not prevent the game from starting.

    def publish(self,text):
        row = dict(time=int(time.time()),text=self.clean(text))
        self.lines = (self.lines+[row])[-self.limit:]
        temp = self.path.with_suffix('.tmp')
        try:
            temp.write_text(json.dumps(self.lines,ensure_ascii=False),'utf8')
            temp.replace(self.path)
        except OSError:
            return '解说已显示但未保存，不要重复游戏操作'


class Adventure:
    def __init__(self, folder):
        self.folder = folder
        self.lock = RLock()
        self.events = []
        self.milestones = []
        self.areas = set()
        self.badges = set()
        self.members = {}
        self.team = []
        self.location = None
        self.frame = 0
        self.battle = None
        self.battles = []
        self.losses = Counter()
        self.last_loss = {}
        self.last_turn = None
        self.guides = defaultdict(list)
        self.wild = defaultdict(Counter)
        self.places = defaultdict(set)
        self.contacts = defaultdict(set)
        self.last_note = {}
        self.last_defeat = None
        self.hinted = set()
        self.tasks = {}
        self.notes = []
        self.note_seq = 0
        self.pending = []
        self.skipped = 0
        self.replaying = True
        for entry in records(folder/'events.jsonl'):
            if not entry or not isinstance(entry.get('state'), dict) or not isinstance(entry.get('action'), dict):
                self.skipped += 1
                continue
            self.ingest(entry['action'], entry['state'])
        for row in records(folder/'plans.jsonl'):
            if not row or not isinstance(row.get('note'), str):
                self.skipped += 1
                continue
            self._apply(row)
        self.replaying = False
        self.export_error = None

    def _event(self, kind, text):
        item = dict(frame=self.frame, map=self.location, kind=kind, text=text)
        self.events.append(item)
        if kind in MILESTONES:
            self.milestones.append(item)

    def _hint(self, text):
        if not self.replaying and text and text not in self.hinted:
            self.hinted.add(text)
            self.pending = (self.pending + [text[:320]])[-3:]

    def take_hints(self):
        with self.lock:
            hints, self.pending = self.pending, []
            return hints

    def _remember(self, area, enemy=None):
        last = self.last_loss.get((area,enemy))
        parts = []
        if last:
            key = (area, last['enemy'])
            parts.append(f"{area} · {last['trainer'] or last['enemy']}，对阵{last['enemy']}历史战败{self.losses[key]}次")
            if last['moves']:
                parts.append('曾见：' + '、'.join(last['moves'][:5]))
            if last.get('sample'):
                parts.append('回合记录：' + last['sample'])
            if last['lead']:
                parts.append('上次首发：' + last['lead'])
        note = self.last_note.get((area,enemy)) or self.last_note.get((area,None))
        if note:
            parts.append('笔记：' + note['note'][:84])
        if self.guides.get(area):
            parts.append('当地对白：' + self.guides[area][-1][:70])
        return '。'.join(parts)

    def _team(self, party):
        if not party:
            return
        self.team = [dict(name=m['name'], level=m['level']) for m in party]
        for m in self.team:
            name, level = m['name'], m['level']
            old = self.members.get(name)
            if old is None:
                self._event('team', f'首次见到队员 {name} Lv.{level}')
            elif level > old:
                self._event('level', f'{name} 升至 Lv.{level}')
            self.members[name] = level

    def _finish(self, result):
        fight = self.battle
        self.battle = None
        self.last_turn = None
        fight.update(result=result, end=self.frame)
        self.battles.append(fight)
        enemy = fight['enemy']
        who = (fight['trainer']+' · ' if fight['trainer'] else '') + enemy
        if result=='defeat':
            key = (fight['map'], enemy)
            self.last_defeat = fight
            self.losses[key] += 1
            self.last_loss[key] = self.last_loss[fight['map'],None] = fight
            self._event('defeat', f'战败 · {who}（本地累计 {self.losses[key]} 次）')
            self.events[-1]['map'] = fight['map']
            self._hint(self._remember(*key) + '。待复盘：上次计划的哪条假设需要验证？')
        elif result=='victory':
            self._event('victory', '获胜 · ' + who)
        else:
            self._event('encounter', '结束对战 · ' + who)

    def ingest(self, action, state):
        with self.lock:
            op = action.get('op')
            scene = state.get('scene')
            self.frame = state.get('frame', self.frame)
            area = state.get('map')
            if op=='load':
                self.battle = None
                self.last_turn = None
                self.last_defeat = None
                self.members.clear()
                self.badges.clear()
                self.team = []
                self.location = None
                self.pending = []
                self.hinted.clear()
                self._event('restore', '读档 · 此前经历仅供参考，任务需与存档核对')
                self._hint('已读档，请核对当前目标、承诺与存档进度。')
            if area and scene in ('field','choice','dialogue','battle','encounter','shop','shop_buy','terminal','storage_menu'):
                if area!=self.location:
                    self.hinted.clear()
                    if scene!='battle':
                        self._hint(self._remember(area))
                self.location = area
                if area not in self.areas:
                    self.areas.add(area)
                    self._event('discovery', f"初到 {area} ({state.get('x')},{state.get('y')})")

            if area and scene in ('shop','shop_buy'):
                self.places[area].add('商店')
            if area and scene in ('terminal','storage_menu'):
                self.places[area].add('电脑')
            if (area and op=='talk' and type(action.get('x')) is int and type(action.get('y')) is int
                    and (action.get('dialogue') or scene in ('shop','choice','encounter'))):
                self.contacts[area].add((action['x'],action['y']))
            lines = [line.replace('\n','') for line in action.get('dialogue',[]) if isinstance(line,str)]
            text = (state.get('last_text') or '').replace('\n','')
            if text and (scene in ('battle','dialogue','evolution') or state.get('new_text')) and text not in lines:
                lines.append(text)
            for line in lines:
                if '精灵的体力都恢复了' in line and self.location:
                    self.places[self.location].add('恢复体力')
                for phrase in line.split('。'):
                    if '得到了' in phrase and phrase.endswith('徽章') and phrase not in self.badges:
                        self.badges.add(phrase)
                        self._event('badge', phrase)
                    if phrase.startswith('得到了') and not phrase.endswith('徽章') and phrase+'。' in line and not state.get('printing'):
                        self._event('item', phrase)
                    if '进化成' in phrase and '恭喜' in line and not state.get('printing'):
                        if not self.events or self.events[-1]['text']!=phrase:
                            self._event('evolution', phrase)
                tip = re.search('抵挡不了|弱点是|克制|效果不好|擅长使用',line)
                if tip and not self.battle and not state.get('printing'):
                    hint = (line[max(0,tip.start()-25):tip.end()] +
                            line[tip.end():].split('。',1)[0][:32]).strip('。')
                    if hint not in self.guides[self.location]:
                        self.guides[self.location].append(hint)
                        self._event('guide', '当地对白 · ' + hint)

            b = state.get('battle') or {}
            foe = b.get('opponent') or {}
            ally = b.get('player') or {}
            if scene=='battle' and foe.get('name') and foe.get('max_hp',1)>0 and b.get('phase') in ('指令','招式'):
                if not self.battle:
                    match = TRAINER.search('。'.join(lines))
                    trainer = match[1] if match else ''
                    enemy = foe['name']
                    lead = f"{ally['name']} Lv.{ally['level']}" if ally.get('level') else ''
                    self.battle = dict(map=self.location, frame=self.frame, trainer=trainer,
                                       enemy=enemy, lead=lead, moves=[], opponents=[])
                    if any('野生' in line and '出现' in line for line in lines):
                        self.wild[self.location][enemy] += 1
                    if self.losses.get((self.location,enemy)):
                        self._hint(self._remember(self.location,enemy))
                if b.get('phase')=='指令' and 'hp' in foe and 'hp' in ally:
                    turn = (ally.get('name'),foe['name'],ally['hp'],foe['hp'])
                    if (self.last_turn and turn[:2]==self.last_turn[:2] and turn[3]<self.last_turn[3]
                            and 'sample' not in self.battle and not b.get('double')):
                        # These are two observed HP snapshots, not a damage formula.
                        self.battle['sample'] = (f'{turn[0]} HP {self.last_turn[2]}→{turn[2]}，'
                                                 f'{turn[1]} HP {self.last_turn[3]}→{turn[3]}')
                    self.last_turn = turn
                if foe['name'] not in self.battle['opponents']:
                    self.battle['opponents'].append(foe['name'])

            party = state.get('party') or []
            if self.battle:
                for line in lines:
                    for actor, move in MOVE.findall(line):
                        evidence = actor+'→'+move
                        if evidence not in self.battle['moves']:
                            self.battle['moves'].append(evidence)
                # A single advance may contain the entire blackout and finish
                # outside battle. Booting in the party selector is not a new fight.
                lost = any('已经没有可用的精灵了' in line for line in lines)
                if lost or (party and all(m.get('hp')==0 for m in party)):
                    self._finish('defeat')
                elif any('被收服了' in line for line in lines):
                    self._event('capture','收服 · '+self.battle['enemy'])
                    self._finish('caught')
                elif any('收到了' in line and '作为奖励' in line for line in lines):
                    self._finish('victory')
                elif scene in ('field','dialogue','encounter'):
                    self._finish('ended')
            if scene in ('field','choice','dialogue','battle','party','menu'):
                self._team(party)

    def _apply(self, row):
        category = row.get('category','fact')
        if category in TASKS:
            ident = row.get('id',len(self.tasks)+1)
            self.tasks[ident] = dict(row,id=ident,status='active')
        elif category in CHANGES:
            task = self.tasks.get(row.get('id'))
            if not task:
                self.skipped += 1
            elif category=='update':
                task['note'] = row['note']
            else:
                task['status'] = {'done':'done','abandon':'abandoned','reopen':'active'}[category]
        elif category in NOTE_CHANGES:
            item = next((n for n in self.notes if n['note_id']==row.get('note_id')),None)
            if item is None:
                self.skipped += 1
            elif category=='edit':
                item['note'] = row['note']
            else:
                self.notes.remove(item)
                self.last_note.clear()
                for n in self.notes:
                    self._index_note(n)
        else:
            self.note_seq += 1
            row['note_id'] = self.note_seq
            self.notes.append(row)
            self._index_note(row)

    def _index_note(self,row):
        category = row.get('category','fact')
        if category in ('failure','review','guide','fact') and row.get('map'):
            self.last_note[row['map'],row.get('enemy')] = row
            self.last_note[row['map'],None] = row

    def publish_brief(self):
        # Optional local reader for the desktop diary. Never copy the vault,
        # personal diary text, screenshots or raw event log into the projection.
        path = self.folder/'adventure-brief.json'
        items = []
        for category in TASKS:
            active = [t for t in self.tasks.values() if t['category']==category and t['status']=='active']
            if active:
                items.append([category,active[-1]['note'][:60]])
        review = next((n for n in reversed(self.notes) if n['category']=='review'),None)
        if review:
            items.append(['review',review['note'][:80]])
        try:
            tmp = path.with_suffix('.tmp')
            tmp.write_text(json.dumps(dict(version=1,items=items),ensure_ascii=False),encoding='utf8')
            tmp.replace(path)
            self.export_error = None
        except OSError as exc:
            self.export_error = type(exc).__name__

    def _write(self, category, note, target):
        note = (note or '').strip()
        if category not in TASKS+NOTES+CHANGES+NOTE_CHANGES:
            raise ValueError('未知记忆分类')
        row = dict(category=category,note=note,map=self.location,frame=self.frame)
        if category in NOTE_CHANGES:
            if not str(target).isdecimal() or not any(n['note_id']==int(target) for n in self.notes):
                raise ValueError('需要已有笔记的 note_id')
            row['note_id'] = int(target)
        elif category in CHANGES:
            if not str(target).isdecimal() or int(target) not in self.tasks:
                raise ValueError('需要已有任务的编号')
            row['id'] = int(target)
        elif category in TASKS:
            row['id'] = max(self.tasks,default=0)+1
        if category in TASKS+NOTES+('update','edit') and not 1<=len(note)<=500:
            raise ValueError('请提供 1–500 字的记录')
        if category in ('review','failure'):
            last = self.last_defeat
            if last:
                row.update(map=last['map'],battle_frame=last['frame'],enemy=last['enemy'])
        with (self.folder/'plans.jsonl').open('a',encoding='utf8') as stream:
            print(json.dumps(row,ensure_ascii=False),file=stream)
        self._apply(row)
        self.publish_brief()
        result = dict(saved=True)
        if 'id' in row:
            result['task'] = dict(self.tasks[row['id']])
        else:
            result['entry'] = row
        if self.export_error:
            result['brief_error'] = self.export_error
        return result

    def query(self,category=None,note=None,target=None):
        with self.lock:
            if note is not None or category in CHANGES+NOTE_CHANGES:
                return self._write(category,note,target)
            active = [dict(t) for t in self.tasks.values() if t['status']=='active']
            if category=='tasks':
                return dict(tasks=[dict(t) for t in self.tasks.values()])
            if category=='battles':
                matches = [b for b in self.battles if not target or target in
                           (b['map'],b['trainer'],b['enemy']) or target in b['opponents']]
                return dict(count=len(matches),battles=matches[-8:])
            if category=='world':
                return dict(areas=sorted(self.areas),wild=dict(self.wild),guides=dict(self.guides),
                            places={k:sorted(v) for k,v in self.places.items()},
                            contacts={k:sorted(v) for k,v in self.contacts.items()})
            if category=='context':
                return dict(map=self.location,party=self.team,active=active,last_defeat=self.last_defeat,
                            here=self._remember(self.location),notes=self.notes[-3:])
            if category in NOTES:
                return dict(notes=[n for n in self.notes if n.get('category')==category][-20:])
            if category:
                raise ValueError('查询请用 context、tasks、battles 或 world')
            return dict(areas=sorted(self.areas),milestones=self.milestones[-30:],
                        recent=self.events[-8:],notes=self.notes[-20:],tasks=active,
                        here=self._remember(self.location),skipped=self.skipped,brief_error=self.export_error)


def memories(folder):
    book = Adventure(folder)
    return dict(areas=sorted(book.areas),events=book.events)


def recall(folder,category=None,note=None,target=None):
    return Adventure(folder).query(category,note,target)
