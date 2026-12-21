"""Explicit player selections and bounded animation waits. No battle policy."""


def advance_battle(state, step, interrupted):
    elapsed = turns = waiting = 0
    lines = []
    previous = ''
    entering = state.get('scene')=='encounter'
    returning = panel_frames = 0
    while True:
        battle = state.get('battle', {})
        if interrupted():
            stop = 'interrupted'
            break
        if entering and state.get('scene') in ('encounter','special') and elapsed<300:
            state = step('')
            elapsed += 1
            continue
        entering = False
        # The overworld callback resumes before the fade-in finishes.
        if state.get('scene') in ('battle_return','field_return') or (returning and state.get('scene')=='field'):
            if elapsed>=900 or returning>=180 or (returning>=48 and state.get('scene')=='field'):
                stop = 'limit' if state.get('scene') in ('battle_return','field_return') else 'field'
                break
            state = step('')
            returning += 1
            elapsed += 1
            continue
        if returning and state.get('scene')=='menu_transition' and returning<90:
            state=step('')
            returning+=1
            elapsed+=1
            continue
        if state.get('scene') in ('evolution','saving','summary_transition'):
            if state['scene']=='saving':
                # The map reappears before START accepts input again.
                returning=1
            limit=2400 if state['scene']=='evolution' else 900
            if elapsed>=limit or turns>=12:
                stop='limit'
                break
            text=state.get('last_text','')
            if text and not state.get('printing') and text!=previous:
                lines.append(text)
                previous=text
            waiting=waiting+1 if state.get('text_box')=='page_wait' else 0
            if waiting>30:
                stop='stalled'
                break
            key='A' if waiting==3 else ''
            turns+=bool(key)
            state=step(key)
            elapsed+=1
            continue
        if state.get('scene') != 'battle':
            stop = state.get('scene', 'unknown')
            break
        if battle.get('phase') != '等待或战斗文本':
            # The callback changes one video frame before the menu is drawn.
            if elapsed and battle.get('phase')=='指令':
                state=step('')
                elapsed+=1
                if interrupted():
                    stop='interrupted'
                    break
                if state.get('battle',{}).get('phase')!='指令':
                    stop='changed'
                    break
            stop = 'decision'
            break
        text = state.get('last_text', '')
        if not battle.get('text_active') and not (previous and text.startswith(previous)):
            text = ''
        if text and text != previous:
            if previous and text.startswith(previous):
                lines[-1] = text
            else:
                lines.append(text)
        previous = text
        if elapsed >= 900 or turns >= 12:
            stop = 'limit'
            break
        waiting = waiting + 1 if battle.get('page_wait') else 0
        if waiting > 30:
            stop = 'stalled'
            break
        # The two stat pages share an opcode. Give each time to draw;
        # only advance while the level panel still owns input.
        panel_frames = panel_frames+1 if battle.get('level_panel') else 0
        key = 'A' if waiting==3 or panel_frames in (45,90) else ''
        turns += bool(key)
        state = step(key)
        elapsed += 1
    return dict(state=state, stop=stop, elapsed=elapsed, turns=turns, dialogue=lines)


def select_battle(state, target, press, interrupted):
    battle = state['battle']
    phase = battle['phase']
    if phase=='询问' and not battle.get('double') and battle.get('options')==['是','否']:
        if target not in battle['options']:raise ValueError('Expected 是 or 否')
        goal=battle['options'].index(target)
        moves=0
        if interrupted():return dict(state=state,moves=0,stop='interrupted')
        if battle.get('cursor')!=goal:
            state=press('DOWN' if goal else 'UP')
            moves=1
        current=state.get('battle',{})
        if interrupted():return dict(state=state,moves=moves,stop='interrupted')
        if any(current.get(k)!=battle.get(k) for k in ('phase','prompt','options','double')) or current.get('cursor')!=goal:
            return dict(state=state,moves=moves,stop='changed')
        state=press('A')
        return dict(state=state,moves=moves,stop='interrupted' if interrupted() else 'sent')
    if phase not in ('指令','招式') or battle.get('double'):
        raise ValueError('Select only in a single battle command or move menu')
    commands = battle.get('options', [])
    moves = battle.get('moves', [])
    names = [m.get('name') for m in moves]
    if not isinstance(target, str) or not target:
        raise ValueError('Expected a command or move name')
    using_move = target not in commands
    if using_move:
        if names.count(target)!=1 or not moves[names.index(target)]['pp']:
            raise ValueError('Expected a unique move with PP')
    count = 0
    while True:
        def result(stop):
            return dict(state=state, moves=count, stop=stop)
        if interrupted():
            return result('interrupted')
        b = state.get('battle', {})
        if (state.get('scene')!='battle' or b.get('active')!=battle.get('active')
                or b.get('double') or b.get('phase')!=phase or b.get('moves')!=moves):
            return result('changed')
        if phase=='指令' and b.get('options')!=commands:
            return result('changed')
        options = commands if phase=='指令' else names
        desired = '战斗' if phase=='指令' and using_move else target
        cursor = b.get('cursor')
        if desired not in options or type(cursor)!=int or not 0<=cursor<len(options)<=4:
            return result('unknown')
        goal = options.index(desired)
        if cursor == goal:
            state = press('A')
            if phase=='招式' or not using_move:
                return result('interrupted' if interrupted() else 'sent')
            phase = '招式'
            continue
        # Prefer the full top row when the lower right slot is empty.
        if cursor//2 != goal//2 and (cursor>=2 or cursor%2==goal%2):
            delta = 2 if cursor<2 else -2
        else:
            delta = 1 if cursor%2==0 else -1
        state = press({1:'RIGHT',-1:'LEFT',2:'DOWN',-2:'UP'}[delta])
        count += 1
        if interrupted():
            return result('interrupted')
        if state.get('battle',{}).get('cursor')!=cursor+delta:
            return result('cursor_mismatch')
