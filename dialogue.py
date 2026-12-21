"""Bounded dialogue actions. Only the game adapter authorizes page turns."""

MAX_FRAMES = 900
MAX_TURNS = 12
START_WAIT = 60


def append_text(lines, line):
    # The adapter returns cumulative text while a message is printing.
    if lines and line[0] == lines[-1][0] and line[1].startswith(lines[-1][1]):
        lines[-1] = line
    else:
        lines.append(line)


def wait_signature(state):
    # Frame counters and changing HP alone cannot identify a new prompt.
    battle=state.get('battle',{})
    return (state.get('scene'),state.get('text_box'),state.get('last_text'),
            state.get('printing'),state.get('ready'),battle.get('phase'),
            battle.get('text_active'),battle.get('page_wait'),battle.get('level_panel'))


def converse(op, initial, step, interrupted, *, resumed=False):
    previous=wait_signature(initial)
    unchanged=0
    def tracked(key):
        nonlocal previous,unchanged
        state=step(key)
        current=wait_signature(state)
        unchanged=unchanged+1 if previous==current and not key else 0
        previous=current
        return state

    result=_converse(op,initial,tracked,interrupted,resumed=resumed)
    stop=result['stop']
    state=result['state']
    scene=state.get('scene')
    if stop=='stalled':
        result['reason']='page_not_advanced'
    elif stop=='limit':
        battle=state.get('battle',{})
        if result['turns']>=MAX_TURNS:reason='turn_limit'
        elif state.get('printing'):reason='text_printing'
        elif state.get('text_box')=='script_busy':reason='script_busy'
        elif scene in ('evolution','intro_animation','encounter'):reason='animation'
        elif scene=='battle' and battle.get('unrecognized_prompt'):reason='unrecognized_prompt'
        elif scene in ('battle','dialogue') and unchanged>=MAX_FRAMES-1:reason='no_visible_change'
        elif scene=='battle':reason='battle_wait'
        elif scene=='dialogue':reason='dialogue_wait'
        else:reason='transition'
        result.update(reason=reason,unchanged_frames=unchanged)
    elif stop in ('special','unknown','unsupported'):
        result['reason']='unrecognized_screen'
    elif stop=='decision' and state.get('battle',{}).get('phase')=='询问' and not state['battle'].get('options'):
        result['reason']='unrecognized_prompt'
    return result


def _converse(op, initial, step, interrupted, *, resumed=False):
    if op=='advance' and initial.get('scene') in ('battle','encounter','battle_return','field_return','evolution','saving','summary_transition'):
        from battle_actions import advance_battle
        return advance_battle(initial, step, interrupted)
    state = initial
    elapsed = turns = 0
    lines = []
    started = initial.get('scene') == 'dialogue'
    pending = None
    gap = 0
    ready = 0
    last_wait = None

    while True:
        scene = state.get('scene')
        box = state.get('text_box')
        text = state.get('last_text')
        if scene == 'dialogue':
            started = True
            gap = 0
            if text and (box in ('page_wait', 'end_wait') or state.get('printing')):
                pending = (state.get('speaker') or '', text)
        if pending and (box in ('page_wait', 'end_wait') or scene != 'dialogue'):
            append_text(lines, pending)
            pending = None

        if interrupted():
            stop = 'interrupted'
            break
        if (op=='advance' and scene in ('bag','party','shop_buy')
                and box in ('item_message','sale_message','purchase_message','gift_message')):
            # Acknowledge once. Never continue into a list or another prompt.
            if turns or elapsed>=MAX_FRAMES:
                stop='limit'
                break
            if text:append_text(lines,('',text))
            state=step('B' if scene=='party' else 'A')
            elapsed+=1
            turns+=1
            for _ in range(min(120,MAX_FRAMES-elapsed)):
                if interrupted():break
                if state.get('scene') not in (scene,'bag_transition','special'):break
                if state.get('stable') and state.get('text_box')!=box:break
                state=step('')
                elapsed+=1
            stop='interrupted' if interrupted() else 'stalled' if state.get('text_box')==box else 'message_complete'
            break
        if scene=='field' and state.get('script_idle') is False:
            # Never start a new interaction while the current script owns input.
            started = True
            gap = 0
            ready = 0
            if state.get('map')!=initial.get('map'):
                stop='map_changed'
                break
            if elapsed>=MAX_FRAMES:
                stop='limit'
                break
            state=step('')
            elapsed+=1
            continue
        opening_storage=scene=='storage_menu' and not state.get('options')
        settling=scene in ('field','menu','party','bag','summary','choice') and state.get('stable') is False
        animation=scene in ('bag_transition','intro_animation','menu_transition') or (
            scene=='naming' and not state.get('ready'))
        if opening_storage or (op=='advance' and (settling or animation)):
            if elapsed>=MAX_FRAMES:
                stop='limit'
                break
            state=step('')
            elapsed+=1
            ready=0
            continue
        if scene not in ('field', 'dialogue'):
            stop = scene or 'unsupported'
            break
        if state.get('map') != initial.get('map'):
            stop = 'map_changed'
            break
        if elapsed >= MAX_FRAMES:
            stop = 'limit'
            break

        key = ''
        if scene == 'field':
            ready = 0
            gap += 1
            if started:
                if gap > 8:
                    stop = 'field'
                    break
            elif op != 'talk':
                stop = 'field'
                break
            elif elapsed >= START_WAIT:
                stop = 'no_dialogue'
                break
            if not elapsed and not started:
                key = 'A'
        elif box in ('page_wait', 'end_wait'):
            ready = ready + 1 if last_wait == box else 1
            last_wait = box
            if ready == 3:
                if turns >= MAX_TURNS:
                    stop = 'limit'
                    break
                key = 'B' if box == 'end_wait' else 'A'
                turns += 1
            if ready > 30:
                stop = 'stalled'
                break
        else:
            ready = 0
        state = step(key)
        elapsed += 1

    if pending:
        append_text(lines, pending)
    # A resumed call already received the previous page. Return only its
    # continuation, keeping the speaker and every new message.
    prior = initial.get('last_text')
    if (lines and prior and (resumed or initial.get('text_box') == 'page_wait')
            and lines[0][0] == (initial.get('speaker') or '')
            and lines[0][1].startswith(prior) and len(lines[0][1]) > len(prior)):
        lines[0] = (lines[0][0], lines[0][1][len(prior):].lstrip())
    result = dict(state=state, stop=stop, elapsed=elapsed, turns=turns,
                dialogue=[f'{name}：{text}' if name else text for name, text in lines])
    if started and stop=='field' and state.get('script_idle'):
        result['dialogue_complete'] = True
    return result
