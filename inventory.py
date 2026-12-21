from struct import unpack_from
from emerald import chinese

POCKETS = ('道具','精灵球','招式机器','树果','重要物品')


def shopping(r,iw,s,tasks,cb):
    save,trainer=unpack_from('<II',iw,0x5d8c)
    save-=0x2000000
    trainer-=0x2000000
    if not(0x25000<=save<0x26000 and 0x24000<=trainer<0x25000):return False
    mask=unpack_from('<I',r,trainer+0xac)[0]
    cash=unpack_from('<I',r,save+0x490)[0]^mask
    if cash<=999999:s['money']=cash
    if 0x80dfb89 in tasks:
        s.update(scene='shop',options=['购买','出售','离开'],cursor=r[0x3cd92])
        return True
    bag=cb==0x81aad5d
    pc = cb==0x8085e5d and 0x816c30d in tasks
    if cb==0x8085e5d:
        for task,scene,options in (
                (0x816af99,'pc',['道具','邮箱','装饰','关闭']),
                (0x816b249,'pc_items',['取出道具','存放道具','扔掉道具','取消'])):
            if task in tasks:
                s.update(scene=scene)
                if r[0x3cd94]==3 and r[0x3cd92]<4:
                    s.update(options=options,cursor=r[0x3cd92])
                return True
        if 0x816cb05 in tasks:
            s.update(scene='pc_message')
            return True
    if not bag and not pc and cb!=0x80dfd65:return False
    s.update(scene='bag' if bag else 'shop_buy')
    if pc:
        task=next(i for i in range(0x5e00,0x6080,40) if iw[i+4]==1 and unpack_from('<I',iw,i)[0]==0x816c30d)
        mode=unpack_from('<H',iw,task+14)[0]
        s.update(scene={0:'pc_withdraw',1:'pc_discard'}.get(mode,'pc_list'))
    if bag:
        pocket=r[0x3ce5d]
        if pocket>=5:return True
        s['pocket']=POCKETS[pocket]
        s['bag_mode']=r[0x3ce5c]
        s['ready']=0x81abd29 in tasks
        base=save+[0x560,0x650,0x690,0x790,0x5d8][pocket]
    for off in range(0x5e00,0x6080,40):
        if not iw[off+4] or unpack_from('<I',iw,off)[0]!=0x81ae459:continue
        ptr=unpack_from('<I',iw,off+8)[0]-0x2000000
        n=unpack_from('<H',iw,off+20)[0]
        if not (0<n<=100 and 0<=ptr<=len(r)-8*n):continue
        items=[]
        for j in range(n):
            addr,idx=unpack_from('<Ii',r,ptr+8*j)
            addr-=0x2000000
            if not 0<=addr<len(r):break
            item=dict(name=chinese(r[addr:addr+24]))
            if bag and 0<=idx<64:
                item_id,num=unpack_from('<HH',r,base+4*idx)
                item.update(id=item_id,count=num^(mask&65535))
            elif pc and 0<=idx<50:
                item_id,num=unpack_from('<HH',r,save+0x498+4*idx)
                item.update(id=item_id,count=num)
            elif idx>=0:item.update(id=idx)
            items.append(item)
        s.update(items=items,cursor=sum(unpack_from('<HH',iw,off+32)))
        break
    if bag and s['bag_mode']==3:
        # Selling uses the bag's task, not the purchase list's quantity field.
        s['trade']='sell'
        for off in range(0x5e00,0x6080,40):
            if iw[off+4]!=1:continue
            task=unpack_from('<I',iw,off)[0]
            if task==0x81ad795:
                s['quantity']=unpack_from('<H',iw,off+24)[0]
            elif task==0x8121fdd and r[0x3cd92]<2:
                s.update(confirm=['是','否'],confirm_cursor=r[0x3cd92],
                         prompt=chinese(r[0x21fc4:0x223ac]))
            elif task==0x81ad9c1:
                s['text_box']='sale_message'
            elif task==0x8121f3d:
                s['text_box']='opening'
    elif bag and 0x8121f3d in tasks:
        # Read only the printed portion of the active bag window.
        end=unpack_from('<I',r,0x20288)[0]-0x2000000
        if 0x21fc4<end<=0x223ac:
            s['last_text']=chinese(r[0x21fc4:end])
            s['printing']=bool(r[0x202a3])
            # A completed field-bag notification can be dismissed. Never
            # advance a question, a live printer or a discard/quantity menu.
            if (s['bag_mode']==0 and not s['printing'] and r[end-1]==0xff
                    and s['last_text'].endswith(('。','！')) and '？' not in s['last_text']):
                s['text_box']='item_message'
    if bag and tasks.intersection((0x81acc79,0x81acc05)):
        s.update(scene='bag_actions',action_cursor=r[0x3cd92])
        menu=unpack_from('<I',r,0x3ce54)[0]-0x2000000
        if 0<=menu<=len(r)-0x829 and r[menu+0x824:menu+0x829]==bytes((0,3,1,4,4)):
            s.update(options=['使用','给予','丢弃','取消'],columns=2)
        elif (0<=menu<=len(r)-0x82b and s.get('pocket')=='树果'
              and r[menu+0x824:menu+0x82a]==bytes((9,14,0,3,1,4))):
            s.update(options=['查看标签',None,'使用','给予','丢弃','取消'],columns=2)
        elif (0<=menu<=len(r)-0x829 and s.get('bag_mode')==1
              and 0x81acc05 in tasks and unpack_from('<I',r,menu+0x820)[0]==0x8614042
              and r[menu+0x828]==2 and r[0x3cd94]==1):
            s.update(options=['使用','取消'],columns=1)
    if not bag and not pc:
        for offset in range(0x5e00,0x6080,40):
            if iw[offset+4] and unpack_from('<I',iw,offset)[0]==0x80e0d89:
                s['quantity']=unpack_from('<H',iw,offset+10)[0]
        if 0x8121f3d in tasks:
            s.update(text_box='opening')
            # The shop window has its own printer. Wait for its button control.
            end=unpack_from('<I',r,0x20264)[0]-0x2000000
            if (0x21fc4<end<=0x223ac and r[0x2027f:0x20281]==b'\x01\x01'
                    and r[end-2:end]==b'\xfc\x09'):
                text=chinese(r[0x21fc4:end])
                if '赠送' in text and '纪念球' in text:
                    s.update(text_box='gift_message',last_text=text)
        elif 0x8121fdd in tasks:
            s.update(confirm=['是','否'],confirm_cursor=r[0x3cd92])
        elif 0x80e100d in tasks:s.update(text_box='purchase_message')
    return True



def find_item(state, target, step, interrupted):
    """Search visible bag lists with directional input only."""
    if not isinstance(target,str) or not target.strip():
        raise ValueError('Expected an exact item name')
    elapsed = 0
    visited = set()
    def result(stop):
        return dict(state=state, stop=stop, elapsed=elapsed)

    while True:
        if interrupted():
            return result('interrupted')
        if state.get('scene')!='bag' or not state.get('ready'):
            return result('not_ready')
        pocket = state.get('pocket')
        items = state.get('items', [])
        cursor = state.get('cursor')
        if pocket not in POCKETS or type(cursor)!=int or not 0<=cursor<len(items):
            return result('unknown_list')
        matches = [i for i,item in enumerate(items) if item.get('name')==target and item.get('count',0)>0]
        if len(matches)>1:
            return result('ambiguous')
        if matches:
            if cursor==matches[0]:
                return result('found')
            delta = 1 if cursor<matches[0] else -1
            key,frames = ('DOWN' if delta>0 else 'UP'), 9
        else:
            if pocket in visited:
                return result('not_found')
            visited.add(pocket)
            key,frames = 'RIGHT', 36
        if elapsed+frames>1080:
            return result('limit')
        for i in range(frames):
            if interrupted():
                return result('interrupted')
            state=step(key if i==0 else '')
            elapsed+=1
            if state.get('scene')!='bag':
                return result('changed')
        if matches:
            if state.get('pocket')!=pocket or state.get('items')!=items or state.get('cursor')!=cursor+delta:
                return result('changed')
        elif state.get('pocket')!=POCKETS[(POCKETS.index(pocket)+1)%len(POCKETS)]:
            return result('changed')
