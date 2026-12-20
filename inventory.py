from struct import unpack_from
from emerald import chinese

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
    if not bag and cb!=0x80dfd65:return False
    s.update(scene='bag' if bag else 'shop_buy')
    if bag:
        pocket=r[0x3ce5d]
        if pocket>=5:return True
        s['pocket']=['道具','精灵球','招式机器','树果','重要物品'][pocket]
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
            elif idx>=0:item.update(id=idx)
            items.append(item)
        s.update(items=items,cursor=sum(unpack_from('<HH',iw,off+32)))
        break
    if not bag:
        for offset in range(0x5e00,0x6080,40):
            if iw[offset+4] and unpack_from('<I',iw,offset)[0]==0x80e0d89:
                s['quantity']=unpack_from('<H',iw,offset+10)[0]
        if 0x8121fdd in tasks:s.update(confirm=['是','否'],confirm_cursor=r[0x3cd92])
    return True

