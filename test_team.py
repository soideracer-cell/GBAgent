import unittest
from team_actions import perform

TEAM = [dict(name='One',hp=8),dict(name='Two',hp=2)]


def party(cursor=0,mode=0):
    return dict(scene='party',party_mode=mode,cursor=cursor,ready=True,party=TEAM)


def actions(options, cursor=0):
    return dict(scene='party_actions',cursor=1,options=options,action_cursor=cursor)


def bag(mode,pocket='道具',item=13):
    return dict(scene='bag',bag_mode=mode,ready=True,pocket=pocket,cursor=0,party=TEAM,
                items=[dict(name='Item',id=item,count=1)])


class TeamTest(unittest.TestCase):
    def run_keys(self, op, start, keys='', states=(), stop='sent', member='Two', target='Item'):
        pending = list(zip(keys.split(),states))
        self.assertEqual(len(pending),len(keys.split()))
        state = start
        def step(key):
            nonlocal state
            if key:
                expected,state = pending.pop(0)
                self.assertEqual(key,expected)
            return state
        result = perform(start,op,target,member,step,lambda:False)
        self.assertEqual(result['stop'],stop)
        self.assertEqual(pending,[])

    def test_switch(self):
        self.run_keys('switch',party(mode=1),'DOWN A A',
                      [party(1,1),actions(['换上','概况','取消']),{}])

    def test_reorder(self):
        self.run_keys('reorder',party(1),'A DOWN A UP A',
                      [actions(['概况','换位']),actions(['概况','换位'],1),party(1),party(),{}],target='#1')

    def test_held(self):
        menu = ['概况','道具','取消']
        sub = ['给予','拿出','取消']
        path = [actions(menu),actions(menu,1),actions(sub)]
        self.run_keys('give_item',party(1),'A DOWN A A A',path+[bag(2),dict(scene='choice')])
        self.run_keys('take_item',party(1),'A DOWN A DOWN A',path+[actions(sub,1),{}])

    def test_use(self):
        for mode in (0,1):
            menu = dict(scene='bag_actions',bag_mode=mode,options=['使用','取消'],action_cursor=0)
            self.run_keys('use_item',bag(mode),'A A DOWN A',[menu,party(),party(1),{}])
            self.run_keys('use_item',bag(mode),'A',[dict(menu,action_cursor=1)],'unknown_action')
        self.run_keys('use_item',bag(1,'精灵球',4),'A A',[menu,{}],member=None)

    def test_guard(self):
        self.run_keys('use_item',bag(1,item=76),stop='unsupported_item')
        self.run_keys('switch',party(mode=1),'DOWN',[party(mode=1)],'cursor_mismatch')
        self.run_keys('switch',dict(party(),party=TEAM*2),stop='ambiguous_member')
        self.run_keys('switch',party(),stop='not_ready')
        self.run_keys('take_item',party(),member='#3',stop='unknown_member')
        self.assertEqual(perform(party(),'take_item',None,'One',self.fail,lambda:True)['stop'],'interrupted')
