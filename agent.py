import sys,json,os,urllib.request,urllib.error
HELP = """gba.cmd <命令> [参数]   坐标为地图绝对坐标
观察  observe | inspect | screenshot | look | map [full|地图ID] | atlas [reachable]
移动  plan X Y | walk X Y [--avoid-grass] | approach X Y | navigate 地图ID
交流  talk [X Y] | advance | select 选项或招式 | type_name 名字 | set_clock HH:MM
队伍  details [成员] | box_list | switch 成员 | reorder 成员 成员 | give_item 道具 成员 | take_item 成员
背包  find_item 道具 | use_item 道具 [成员]
手动  press 按键 [帧数 松开帧数] | sequence UP RIGHT A | timeline WAIT:30
记录  save 槽位 | load 槽位 | journal [内容] | memory [context|tasks|battles [地图或对手]|world]
任务  memory goal|plan|task|promise 内容 | memory update ID 内容 | memory done|abandon|reopen ID
笔记  memory fact|hypothesis|guide|training|review|failure|diary 内容 | memory edit ID 内容 | memory delete ID
解说  say "一句话" | 在游戏命令末尾加 --say "一句话"（观众可见，限 120 字）
速度  speed 1|2|4|10（观众固定速度、暂停或接管时不可更改）
服务  start | open | stop | run 脚本.py [参数...] | pause | resume | mcp   详见 AGENTS.md"""

def call(**data):
    return request_at(os.getenv('GBA_PORT','8769'),**data)

def request_at(port,**data):
    req=urllib.request.Request('http://127.0.0.1:'+str(port)+'/',json.dumps(data).encode(),{'X-GBA':'local'})
    try:
        # Evolution can use 2400 frames at normal speed, plus rendering/IO.
        timeout=65 if data.get('op') in ('advance','select','walk','approach','navigate','details','box_list') else 40
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=timeout) as r:return json.load(r)
    except urllib.error.HTTPError as err:raise ValueError(json.load(err)['error'])
def mcp():
    sys.stdin.reconfigure(encoding='utf8')
    ops='details box_list observe inspect talk advance select type_name set_clock find_item switch use_item give_item take_item reorder sequence press timeline journal memory map atlas navigate look plan walk approach save load screenshot pause resume speed say'.split()
    fields=dict(avoid_grass='boolean',member='string',category='string',target='string',x='integer',y='integer',key='string',frames='integer',rest='integer',slot='integer',note='string')
    schema={'type':'object','required':['op'],'properties':{'op':{'type':'string','enum':ops},**{k:{'type':v} for k,v in fields.items()}}}
    schema['properties']['say']=dict(type='string',minLength=1,maxLength=120)
    schema['properties']['value']=dict(type='integer',enum=[1,2,4,10])
    schema['properties']['buttons']=dict(type='array',items=dict(type='string'),minItems=1,maxItems=12)
    schema['properties']['steps']=dict(type='array',items=dict(type='string'),minItems=1,maxItems=64)
    for line in sys.stdin:
        msg=json.loads(line)
        if 'id' not in msg:continue
        reply=dict(jsonrpc='2.0',id=msg['id'])
        method=msg['method'];args=msg.get('params',{})
        if method=='initialize':reply['result']=dict(protocolVersion='2024-11-05',capabilities={'tools':{}},serverInfo=dict(name='gbagent',version='0.2.0'))
        elif method=='tools/list':
            description=(
                'GBA. Optional say field: short public spectator remark on game actions or op=say alone. speed: integer value 1/2/4/10 when agent controls and speed_locked is false. observe state; inspect details; screenshot PNG. look terrain. '
                'Known map tiles, absolute x,y: plan/walk/approach (48 steps per walk, optional avoid_grass); talk x,y approaches then interacts, omit both if facing. '
                'advance intro_animation/dialogue/encounter/battle; check stop, dialogue, state. '
                'target: select exact listed menu option, shop item or quantity (confirm separately), battle command or move; in doubles select 对手1, 对手2, 队友 or 自己 only at 目标 using listed targets; '
                'find_item exact bag name, type_name ASCII alphanumeric, set_clock HH:MM (all three leave confirmation); '
                'details: optional member, opens party summary. box_list: scan current storage grid. 整理精灵: select member, 移动, optional 盒子N, #slot, then 放置 or 换上. '
                'switch/take_item: member (unique name or #1-#6); give_item/use_item: target item and member (omit for balls); reorder: member and destination member in target. '
                'navigate visited map ID; atlas reachable or map ID, omit for all links. map counts; target full or map ID for footprints. '
                'press key e.g. A or B+RIGHT, frames 1-900 rest 0-300. sequence buttons up to 12 stops on events. '
                'timeline steps e.g. UP:12 WAIT:1 unguarded, max 1200 frames. '
                'save/load slot 1-99. journal read/append note. memory category context/tasks/battles (optional target)/world; write note goal/plan/task/promise/fact/hypothesis/guide/training/review/failure/diary; update + target ID + note, done/abandon/reopen + target ID. Notes: edit + target note ID + note, delete + target note ID.')
            reply['result']={'tools':[dict(name='gba',description=description,inputSchema=schema)]}
        elif method=='tools/call':
            try:
                if args['name']!='gba':raise ValueError('tool')
                params=args['arguments']
                if params.get('op') not in ops or not set(params)<=schema['properties'].keys():raise ValueError('unknown operation or field')
                if params['op']=='screenshot':
                    image=call(**params,inline=True)
                    reply['result']=dict(content=[image])
                    print(json.dumps(reply),flush=True)
                    continue
                result=call(**params)
                reply['result']=dict(content=[dict(type='text',text=json.dumps(result,ensure_ascii=False,separators=(',',':')))])
            except Exception as err:reply['result']=dict(isError=True,content=[dict(type='text',text=str(err))])
        elif method=='ping':reply['result']={}
        else:reply['error']=dict(code=-32601,message='unknown method')
        print(json.dumps(reply),flush=True)
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf8')
    if sys.argv[1:]==['mcp']:mcp()
    else:
        op,*a=sys.argv[1:] or ['observe']
        if op in ('help','-h','--help') or '--help' in a:
            print(HELP)
            sys.exit(0)
        opts={}
        remark={}
        if op=='say':
            remark['say']=' '.join(a)
        elif '--say' in a:
            if len(a)<2 or a[-2]!='--say' or a.count('--say')!=1:
                sys.exit('在命令末尾追加 --say "解说内容"')
            remark['say']=a[-1]
            a=a[:-2]
        if op=='speed':
            if len(a)!=1 or a[0] not in ('1','2','4','10'):sys.exit('speed 1|2|4|10')
            opts=dict(value=int(a[0]))
        elif op=='details':
            if len(a)>1:sys.exit('details [MEMBER]')
            if a:opts=dict(member=a[0])
        elif op=='talk' and a:
            if len(a)!=2:sys.exit('talk [x y]')
            opts=dict(x=int(a[0]),y=int(a[1]))
        elif op=='press':opts=dict(zip(('key','frames','rest'),a))
        elif op=='timeline':opts=dict(steps=a)
        elif op in ('select','type_name','set_clock','find_item'):opts=dict(target=' '.join(a))
        elif op in ('switch','take_item','use_item','give_item','reorder'):
            if op in ('switch','take_item') and len(a)==1:opts=dict(member=a[0])
            elif op=='reorder' and len(a)==2:opts=dict(member=a[0],target=a[1])
            elif op in ('use_item','give_item') and len(a)==2:opts=dict(target=a[0],member=a[1])
            elif op=='use_item' and len(a)==1:opts=dict(target=a[0])
            else:sys.exit('switch/take_item MEMBER | give_item ITEM MEMBER | use_item ITEM [MEMBER] | reorder MEMBER DEST')
        elif op=='sequence':opts=dict(buttons=[k.upper() for k in a])
        elif op=='memory' and a:
            category=a[0]
            opts=dict(category=category)
            if category in ('done','abandon','reopen','update','battles','edit','delete'):
                if len(a)>1:opts['target']=a[1]
                if category in ('update','edit'):opts['note']=' '.join(a[2:])
            elif len(a)>1:opts['note']=' '.join(a[1:])
        elif op in ('atlas','navigate','map') and a:opts=dict(target=a[0])
        elif op in ('walk','plan','approach'):
            if len(a)<2 or a[2:] not in ([],['--avoid-grass']):sys.exit(op+' x y [--avoid-grass]')
            opts=dict(x=int(a[0]),y=int(a[1]),avoid_grass=len(a)==3)
        elif op=='journal' and a:opts=dict(note=' '.join(a))
        elif op in ('save','load') and a:opts=dict(slot=a[0])
        print(json.dumps(call(op=op,**opts,**remark),ensure_ascii=False,separators=(",",":")))


