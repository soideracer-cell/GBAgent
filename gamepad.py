"""GBA button chords and exact, bounded, frame-based input."""
import re
BUTTONS=frozenset('A B L R SELECT START LEFT RIGHT UP DOWN'.split())
DIRECTIONS=frozenset('LEFT RIGHT UP DOWN'.split())

def chord(value):
    if not isinstance(value,str):raise ValueError('key must be a string')
    value=value.strip().upper()
    if value in ('','WAIT'):return ''
    parts=re.sub(r'\s*\+\s*','+',value).replace('+',' ').split()
    held=set(parts)
    if (not held or held-BUTTONS or value.startswith('+') or value.endswith('+')
        or re.search(r'\+\s*\+',value)):
        raise ValueError('invalid GBA key or chord')
    if {'UP','DOWN'}<=held or {'LEFT','RIGHT'}<=held:
        raise ValueError('opposite directions')
    return ' '.join(dict.fromkeys(parts))

def count(value,lo,hi):
    if isinstance(value,str) and value.isascii() and value.isdigit():value=int(value)
    if type(value) is not int or not lo<=value<=hi:raise ValueError(f'frames must be {lo}..{hi}')
    return value

def segments(a):
    if a.get('op')=='press':
        key=chord(a.get('key',''))
        n=count(a.get('frames',6),1,900)
        rest=count(a.get('rest',24),0,300)
        return [(key,n),('',rest)]
    steps=a.get('steps')
    if not isinstance(steps,list) or not 1<=len(steps)<=64:
        raise ValueError('timeline needs 1..64 KEY:frames steps')
    result=[]
    for token in steps:
        if not isinstance(token,str):raise ValueError('expected KEY:frames')
        key,sep,duration=token.partition(':')
        if not key.strip() or not sep:raise ValueError('expected KEY:frames')
        result.append((chord(key),count(duration,1,900)))
    if sum(n for _,n in result)>1200:raise ValueError('maximum 1200 frames')
    return result

def sequence(values):
    if not isinstance(values,list) or not 1<=len(values)<=12:
        raise ValueError('sequence needs 1..12 keys')
    return [chord(v) or 'WAIT' for v in values]
