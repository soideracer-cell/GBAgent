"""EX+ DP trainer and Pokémon naming screens."""
from struct import unpack_from
from emerald import chinese

ROWS = ('ABCDEF', 'GHIJKL', 'MNOPQRS', 'TUVWXYZ')
PAGES = ('upper', 'lower', 'symbols')
# Template pointer, template ID, return callback. Other naming screens
# share the main callback and must not inherit these input limits.
TEMPLATES = {
    (0x858bfa8, 0, 0x8031679): ('trainer', 7),
    (0x858bfc0, 2, 0x8038421): ('nickname', 10),
    (0x858bfc0, 3, 0x80efe99): ('nickname', 10),
}


def keyboard(r, iw):
    base = unpack_from('<I', r, 0x39f94)[0] - 0x2000000
    if not 0 <= base <= len(r)-0x1e40:
        return {}
    template = unpack_from('<IB15xI', r, base+0x1e28)
    if template not in TEMPLATES:
        return {}
    kind, capacity = TEMPLATES[template]
    page = r[0x206a4]
    x, y = r[0x2065e], r[0x20660]
    if page >= len(PAGES) or x > (6 if page == 2 else 8) or y > 3:
        return {}
    raw = r[base+0x1800:base+0x1800+capacity+1]
    if 255 not in raw:
        return {}
    enabled = any(iw[i+4]==1 and unpack_from('<I',iw,i)[0]==0x80e465d
                  and unpack_from('<H',iw,i+8)[0]==1 for i in range(0x5e00,0x6080,40))
    return dict(scene='naming', name=chinese(raw), page=PAGES[page],
                cursor=[x, y], capacity=capacity, kind=kind,
                ready=enabled and r[base+0x1e10] == 2 and r[base+0x1e22] == (page + 1) % 3)


def position(char):
    if char.isdigit():
        return 'symbols', int(char) % 5, int(char) // 5
    for row, letters in enumerate(ROWS):
        if char.upper() in letters:
            return ('upper' if char.isupper() else 'lower'), letters.index(char.upper()), row
    raise ValueError('Unsupported character')


def type_name(state, target, step, interrupted):
    capacity = state.get('capacity', 7)
    kind = state.get('kind')
    if not (isinstance(target, str) and target.isascii() and target.isalnum()
            and len(target) <= capacity):
        raise ValueError(f'Use 1-{capacity} ASCII letters or digits')
    elapsed = 0
    prefix = state.get('name', '')

    def result(stop):
        return dict(state=state, elapsed=elapsed, stop=stop)

    while True:
        if interrupted():
            return result('interrupted')
        if state.get('scene') != 'naming' or not state.get('ready'):
            return result('not_ready')
        if state['name'] != prefix or not target.startswith(prefix):
            return result('name_mismatch')
        if target == prefix:
            return result('typed')
        page, tx, ty = position(target[len(prefix)])
        x, y = state['cursor']
        width = 6 if state['page'] == 'symbols' else 8
        if page != state['page']:
            key, frames = 'SELECT', 60
        elif x == width:
            key, frames = 'LEFT', 4
        elif x != tx:
            key, frames = ('RIGHT' if tx > x else 'LEFT'), 4
        elif y != ty:
            key, frames = ('DOWN' if ty > y else 'UP'), 4
        else:
            prefix += target[len(prefix)]
            # A full name starts a separate animation that moves the cursor to OK.
            key, frames = 'A', 60 if len(prefix)==capacity else 6
        if elapsed + frames > 1200:
            return result('limit')
        before = state
        stable = 0
        for i in range(frames):
            if interrupted():
                return result('interrupted')
            state = step(key if i == 0 else '')
            elapsed += 1
            if (state.get('scene') != 'naming' or state.get('kind') != kind
                    or state.get('capacity', 7) != capacity):
                return result('changed')
            page_changed = key == 'SELECT' and state['page'] != before['page']
            at_ok = key == 'A' and len(prefix)==capacity and state['cursor']==[width, 2]
            if (page_changed or at_ok) and state.get('ready'):
                # Allow one released frame after the input task is enabled.
                stable += 1
                if stable >= 2:
                    break
            else:
                stable = 0
        if key != 'A' and (before['page'], before['cursor']) == (state['page'], state['cursor']):
            return result('stalled')
