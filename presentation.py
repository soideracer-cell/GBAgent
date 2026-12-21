"""Only expose information relevant to the current screen."""
def pick(obj, names):
    return {k:obj[k] for k in names.split() if k in obj}


def live_view(state,remarks,owner,paused,speed,audio,rate):
    """Only fields used by the read-only broadcast layout."""
    state=state or {}
    return dict(frame=state.get('frame'),scene=state.get('scene'),owner=owner,
                paused=paused,speed=speed,audio=audio,rate=rate,
                party=[pick(m,'name level hp max_hp status') for m in state.get('party',[])[:6]],
                remark=remarks[-1]['text'] if remarks else '')

def enemy(mon):
    out=pick(mon,'name level')
    total,hp=mon.get('max_hp',0),mon.get('hp')
    if total and hp is not None:
        # Never report fainted or full while the bar is partial.
        out['hp_pct']=0 if hp<=0 else 100 if hp>=total else max(1,min(99,round(100*hp/total)))
    return out

def stable_screen(s):
    """A recognized resting screen or input point, not permission to press A."""
    scene=s.get('scene')
    if s.get('warping') or s.get('printing'):return False
    if scene=='field':return s.get('script_idle') is True
    if scene in ('dialogue','evolution'):return s.get('text_box') in ('page_wait','end_wait')
    if scene=='battle':
        b=s['battle']
        return bool(b.get('phase') in ('指令','招式','目标') or b.get('page_wait')
                    or (b.get('phase')=='询问' and b.get('options')))
    if s.get('text_box') in ('sale_message','item_message'):return True
    if scene=='bag' and s.get('trade')=='sell' and ('quantity' in s or s.get('confirm')):return True
    if scene in ('party_actions','bag_actions'):return bool(s.get('options'))
    if scene=='summary':return bool(s.get('ready') or s.get('new_move'))
    if scene=='shop_buy':
        return s.get('text_box')!='opening' and bool(s.get('items') or s.get('confirm'))
    if 'ready' in s:return bool(s['ready'])
    if scene in ('title','storage_message','pc_message'):return True
    return bool(s.get('options') and ('cursor' in s or 'action_cursor' in s))


def compact(state,detail=False):
    scene=state.get('scene','unknown')
    out={'scene':scene,**pick(state,'stable saved slot')}
    if state.get('paused'):out['paused']=True
    if detail:out.update(pick(state,'frame profile'))
    if 'owner' in state:out.update(pick(state,'frame owner realtime paused speed speed_locked'))
    if scene in ('field','dialogue','choice','encounter'):
        out.update(pick(state,'map x y facing text_box'))
    if state.get('new_text') or (scene!='field' and state.get('last_text')):
        out.update(pick(state,'speaker last_text printing'))
        if detail:out.update(pick(state,'speaker_source'))
    out.update(pick(state,'cursor options prompt starter_index action_cursor action_count first_action page confirm confirm_cursor quantity pocket'))
    if scene in ('clock','choice','bag','bag_actions','starter'):out.update(pick(state,'time ready'))
    if scene=='naming':out.update(pick(state,'kind name capacity ready'))
    if scene in ('shop_buy','bag','party'):out.update(pick(state,'text_box trade printing'))
    if scene=='bag_actions':out.update(pick(state,'columns'))
    if scene in ('shop','shop_buy','bag','bag_actions'):out.update(pick(state,'money'))
    if 'items' in state:
        items=state['items']
        i=max(0,state.get('cursor',0)-2) if not detail and len(items)>7 else 0
        out['items']=items if detail else [pick(item,'name count') for item in items[i:i+7]]
        if len(items)>len(out['items']):out.update(offset=i,total=len(items))
    if scene in ('party','party_actions'):
        out['party']=[pick(m,'name level hp max_hp status_bits status') for m in state.get('party',[])]
    if scene=='summary':out.update(pick(state,'member member_index moves new_move exp ready'))
    if scene=='evolution':out.update(pick(state,'text_box'))
    if scene in ('storage','box_actions','box_exit','box_destination','box_header','box_jump'):
        out.update(pick(state,'ready mode box box_name area slot selected occupants holding quick'))
        if state.get('mode')=='存放精灵' or detail:
            out['party']=[pick(m,'name level') for m in state.get('party',[])]
    if 'battle' in state:
        b=state['battle']
        v=pick(b,'phase prompt options cursor target target_is_ally page_wait level_panel')
        if b.get('slots'):
            v.update(pick(b,'double active allies opponents'))
            if b.get('phase')=='目标':
                from battle_actions import battle_targets
                v['targets']=battle_targets(b)
            v['slots']=[pick(m,'name level hp max_hp') if i in b.get('allies',[0,2]) else enemy(m)
                        for i,m in enumerate(b['slots'])]
        v.update(player=pick(b['player'],'name level hp max_hp'),opponent=enemy(b['opponent']))
        if detail or b.get('phase') in ('指令','招式'):v.update(pick(b,'moves'))
        out['battle']=v
    return out

def present(op,result):
    if op=='plan':return pick(result,'path stop reason')
    if op=='look':
        g=result['grid']
        grid=pick(g,'origin rows legend exits objects')
        # One hex digit per tile, aligned with rows. Omit uniform elevations.
        heights=g.get('heights',[])
        if len({h for row in heights for h in row})>1:
            grid['heights']=[''.join(format(h,'x') for h in row) for row in heights]
        return dict(state=compact(result['state']),grid=grid)
    if 'state' in result:
        view=compact(result['state'])
        if op in ('advance','talk') and result.get('dialogue'):
            last=view.get('last_text')
            speaker=view.get('speaker')
            line=f'{speaker}：{last}' if speaker else last
            duplicate=line and result['dialogue'][-1]==line
            if view.get('scene')=='dialogue' or duplicate:
                view.pop('last_text',None)
                view.pop('speaker',None)
        return {**result,'state':view}
    if 'frame' in result and op!='screenshot':return compact(result,op=='inspect')
    return result
