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


def converse(op, initial, step, interrupted, *, resumed=False):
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
        if opening_storage or (op=='advance' and (scene=='intro_animation' or
                (scene=='naming' and not state.get('ready')))):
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
