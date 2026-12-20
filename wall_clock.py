"""EX+ DP wall clock. Adjust by normal directional input, never confirm."""
import re
import struct

ADJUST = 0x8134ce9
CONFIRM = 0x8134e31
DAY = 24 * 60
MAX_FRAMES = 960


def clock_view(iw, r):
    for offset in range(0x5e00, 0x6080, 40):
        fn = struct.unpack_from('<I', iw, offset)[0]
        if not iw[offset+4] == 1 or fn not in (ADJUST, CONFIRM):
            continue
        hour, minute, motion = struct.unpack_from('<3H', iw, offset+12)
        if hour >= 24 or minute >= 60:
            break
        time = f'{hour:02}:{minute:02}'
        if fn == ADJUST:
            return dict(scene='clock', time=time, ready=motion == 0)
        if r[0x3cd92] in (0, 1):
            return dict(scene='choice', time=time, prompt='确认时间',
                        options=['是','否'], cursor=r[0x3cd92], text_box='choice')
    return dict(scene='clock_transition')


def minutes(value):
    if not isinstance(value, str) or not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', value):
        raise ValueError('Expected HH:MM (00:00-23:59)')
    return int(value[:2])*60 + int(value[3:])


def set_clock(state, target, step, interrupted):
    goal = minutes(target)
    elapsed = 0
    key = ''
    while True:
        if interrupted():
            stop = 'interrupted'
            break
        if state.get('scene') != 'clock':
            stop = 'changed' if elapsed else 'not_ready'
            break
        current = minutes(state['time'])
        if state['ready'] and current == goal:
            stop = 'adjusted'
            break
        if elapsed >= MAX_FRAMES:
            stop = 'limit'
            break
        # The displayed minute changes before the hand settles. Release
        # immediately at the target, then recheck once motion has stopped.
        if current == goal:
            key = ''
        elif state['ready']:
            key = 'RIGHT' if (goal-current) % DAY <= DAY//2 else 'LEFT'
        state = step(key)
        elapsed += 1
    return dict(state=state, elapsed=elapsed, stop=stop)
