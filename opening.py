"""Observed EX+ DP opening screens. Never auto-select a save or character."""
from struct import unpack_from

# Only these observed animation tasks may be waited through without input.
ANIMATIONS = {
    0x802f8d9, 0x802fab1, 0x802fba5, 0x80300b1, 0x803027d, 0x80307b1, 0x80308b1, 0x8030929,
    0x80309cd, 0x8030a2d, 0x8030bcd, 0x8030c19, 0x8030c91,
    0x8030cd5, 0x8030d85, 0x8030dc9, 0x8030e09, 0x8030ed5, 0x8030f7d,
    0x8031015, 0x8031091, 0x8031105, 0x803261d, 0x8031145, 0x8031221,
    0x8031259, 0x803133d, 0x80313e5, 0x80314c5, 0x8031581, 0x80315bd, 0x8031631,
}


def opening(cb, tasks, iw, r):
    if cb in (0x816cead,0x816cc55,0x80aa7a5,0x80aaeb9,0x8031679,0x80e2e05,0x8085ef9):
        return dict(scene='intro_animation')
    # During palette fades the displayed menu may still ignore input.
    fading=bool(r[0x37fdb]&0x80)
    if cb==0x816cc01:
        if fading or tasks.intersection({0x816cf19,0x816d12d}):
            return dict(scene='intro_animation')
        return dict(scene='opening',prompt='观看片头或按 START 跳过')
    if cb==0x80aab2d:
        if 0x80aad65 in tasks and not fading:
            return dict(scene='title',prompt='按 START 进入菜单')
        return dict(scene='intro_animation')
    if cb!=0x802f6b1:
        return {}
    task=unpack_from('<I',iw,0x5e00)[0]
    if not iw[0x5e04]:
        return {}
    if task==0x803024d:
        if fading:return dict(scene='intro_animation')
        mode,cursor=unpack_from('<HH',iw,0x5e08)
        count=unpack_from('<H',iw,0x5e20)[0]
        if mode==0 and count==2 and cursor<2:
            return dict(scene='main_menu',cursor=cursor,options=['新游戏','设置'])
        return dict(scene='main_menu',cursor=cursor)
    if task in (0x8030e39,0x8031189) and r[0x3cd92]<2:
        gender=task==0x8030e39
        return dict(scene='choice',cursor=r[0x3cd92],text_box='choice',
                    prompt='角色' if gender else '确认名字',
                    options=['男','女'] if gender else ['是','否'])
    if task==0x8031041:
        return dict(scene='dialogue',text_box='page_wait')
    if task in ANIMATIONS:
        return dict(scene='intro_animation')
    return {}
