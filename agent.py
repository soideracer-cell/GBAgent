import sys,json,os,urllib.request,urllib.error
def call(**data):
    req=urllib.request.Request('http://127.0.0.1:'+os.getenv('GBA_PORT','8769')+'/',json.dumps(data).encode(),{'X-GBA':'local'})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=40) as r:return json.load(r)
    except urllib.error.HTTPError as err:raise ValueError(json.load(err)['error'])
def mcp():
    ops='observe inspect sequence press timeline journal memory map atlas look plan walk save load screenshot pause resume'.split()
    fields=dict(category='string',target='string',x='integer',y='integer',key='string',frames='integer',rest='integer',slot='integer',note='string')
    schema={'type':'object','required':['op'],'properties':{'op':{'type':'string','enum':ops},**{k:{'type':v} for k,v in fields.items()}}}
    schema['properties']['buttons']=dict(type='array',items=dict(type='string'),minItems=1,maxItems=12)
    schema['properties']['steps']=dict(type='array',items=dict(type='string'),minItems=1,maxItems=64)
    for line in sys.stdin:
        msg=json.loads(line)
        if 'id' not in msg:continue
        reply=dict(jsonrpc='2.0',id=msg['id'])
        method=msg['method'];args=msg.get('params',{})
        if method=='initialize':reply['result']=dict(protocolVersion='2024-11-05',capabilities={'tools':{}},serverInfo=dict(name='gbagent',version='0.1.0'))
        elif method=='tools/list':reply['result']={'tools':[dict(name='gba',description='GBA. observe compact current scene. inspect current screen details. sequence buttons uppercase list up to 12, WAIT allowed; stops at events. screenshot returns PNG. look for terrain. plan or walk with absolute x,y in local grid. map for travel history. atlas with optional target map ID for observed directed legs; approach points are approximate. press key A B L R START SELECT UP DOWN LEFT RIGHT or empty wait, frames 1-900 rest 0-300. Chords e.g. B+RIGHT. timeline steps e.g. B+RIGHT:20 B+UP:12 WAIT:1. Exact frames, no gaps or event guards, max 1200 frames. journal note optional. memory reads highlights, add note with category fact, hypothesis, guide, task, training or failure. save/load slot 1-99.',inputSchema=schema)]}
        elif method=='tools/call':
            try:
                if args['name']!='gba':raise ValueError('tool')
                params=args['arguments']
                if params.get('op') not in ops or not set(params)<=schema['properties'].keys():raise ValueError('unknown operation or field')
                if params['op']=='screenshot':
                    image=call(op='screenshot',inline=True)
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
        opts={}
        if op=='press':opts=dict(zip(('key','frames','rest'),a))
        elif op=='timeline':opts=dict(steps=a)
        elif op=='sequence':opts=dict(buttons=[k.upper() for k in a])
        elif op=='memory' and a:opts=dict(category=a[0],note=' '.join(a[1:]))
        elif op=='atlas' and a:opts=dict(target=a[0])
        elif op in ('walk','plan'):opts=dict(x=int(a[0]),y=int(a[1]))
        elif op=='journal' and a:opts=dict(note=' '.join(a))
        elif op in ('save','load') and a:opts=dict(slot=a[0])
        print(json.dumps(call(op=op,**opts),ensure_ascii=False))


