import struct
def chinese(b):
    out=''
    it=iter(b)
    marks={0xb5:'♂',0xb6:'♀',0xb7:'元',0xab:'！',0x3e:'：',0xac:'？',0:' ',0x36:'；',0x37:'。',0x3d:'？',0xb0:'…',0x5c:'（',0x5d:'）',0x38:'！',0x3b:'，',0x3c:'。',0xfe:'\n',0xfa:'\n',0xfb:'\n',0xb1:'“',0xb2:'”'}
    for v in it:
        if v==255:break
        if v==0xfc:
            code=next(it,None)
            if code in (9,10):continue
            if code in (0x0b,0x10):  # Sound cue, followed by a little-endian effect ID.
                next(it,None)
                next(it,None)
                continue
            if code in (1,2,3,8):
                next(it,None)
                continue
            if code==4:
                for _ in range(3):next(it,None)
                continue
            out+=f"[ctrl:{code}]"
            continue
        if 1<=v<=30 and v not in (6,0x1b):
            lo=next(it,None)
            if lo is None:break
            i=(v-1-(v>6)-(v>27))*247+lo
            if i>=3755:i+=5  # GB2312 omits five unassigned positions after level one
            a,z=divmod(i,94)
            out+=bytes([176+a,161+z]).decode('gb2312','replace')
        elif 187<=v<=238:out+=chr(v-187+65 if v<213 else v-213+97)
        elif 161<=v<=170:out+=str(v-161)
        else:out+=marks.get(v,f'[{v:02x}]')
    return out






