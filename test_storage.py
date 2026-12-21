import unittest
from menu_action import select_option
from storage import scan_box, storage_view
from team_actions import perform
from presentation import compact


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.keys=[]
        self.mon=dict(name='A',level=7)
        self.grid=dict(scene='storage',area='box',slot=1,box=1,mode='取出精灵',
                       ready=True,occupants=[dict(name='A',slot=2)])

    def select(self,start,target,frames):
        frames=iter(frames)
        def press(key):
            self.keys.append(key)
            return next(frames)
        return select_option(start,target,press,lambda:False)

    def test_organize_carry(self):
        state=dict(self.grid,mode='整理精灵',holding=True,quick=False,selected=self.mon)
        with self.assertRaises(ValueError):self.select(state,'A',[])
        self.assertEqual(self.select(dict(state,quick=True),'#1',[])['stop'],'quick_mode')
        self.assertEqual(self.select(state,'#2',[dict(state,slot=2,holding=False)])['stop'],'changed')
        self.assertEqual(self.keys,['RIGHT'])
        self.keys.clear()
        header=dict(state,area='header')
        result=self.select(state,'盒子2',[header,dict(header,box=2),dict(state,box=2,slot=3)])
        self.assertEqual(self.keys,['UP','RIGHT','DOWN'])
        self.assertEqual(result['stop'],'reached')
        self.assertTrue(compact(result['state'])['holding'])

    def test_slot_only_opens_menu(self):
        x=self.select(self.grid,'#2',[dict(self.grid,slot=2,selected=self.mon),dict(scene='box_actions')])
        self.assertEqual(self.keys,['RIGHT','A'])
        self.assertEqual(x['state']['scene'],'box_actions')

    def test_stale_slot(self):
        x=self.select(self.grid,'A',[dict(self.grid,slot=2,selected=dict(name='B'))])
        self.assertEqual(x['stop'],'changed')
        self.assertEqual(self.keys,['RIGHT'])

    def test_duplicates(self):
        self.grid['occupants'].append(dict(name='A',slot=3))
        self.assertEqual(self.select(self.grid,'A',[])['stop'],'ambiguous_member')

    def test_destination_full_or_changed(self):
        start=dict(self.grid,scene='box_destination',mode='存放精灵',selected=self.mon)
        full=dict(start,box=2,occupants=[{}]*30)
        self.assertEqual(self.select(start,'盒子2',[full])['stop'],'full')
        self.assertEqual(self.select(start,'盒子2',[dict(full,selected=None)])['stop'],'changed')
        self.assertEqual(self.keys,['RIGHT','RIGHT'])

    def test_different_box_jump_and_deposit(self):
        start=dict(self.grid,scene='box_jump',area='header')
        self.assertEqual(self.select(start,'盒子2',[dict(start,box=2),self.grid])['stop'],'sent')
        self.assertEqual(self.keys,['RIGHT','A'])

    def test_scan_only_moves_and_restores(self):
        def step(key):
            if key:self.keys.append(key)
            if len(self.keys)==1:return dict(self.grid,slot=2,selected=self.mon)
            return self.grid
        result=scan_box(self.grid,step,lambda:False)
        self.assertEqual(self.keys,['RIGHT','LEFT'])
        self.assertEqual(result['entries'],[dict(self.mon,slot=2)])
        self.assertEqual(result['state']['slot'],1)

    def test_interrupted_scan(self):
        def step(key):
            self.keys.append(key)
            return self.grid
        self.assertEqual(scan_box(self.grid,step,lambda:bool(self.keys))['stop'],'interrupted')
        self.assertEqual(self.keys,['RIGHT'])

    def test_invalid_storage_pointer(self):
        state={}
        storage_view(bytes(262144),bytes(32768),state,set(),0x80c7d55)
        self.assertFalse(state['ready'])
        self.assertNotIn('occupants',state)

    def test_details_read_summary(self):
        party=dict(scene='party',ready=True,party_mode=0,cursor=0,party=[self.mon])
        menu=dict(scene='party_actions',cursor=0,action_cursor=0,options=['概况','取消'])
        summary=dict(scene='summary',member=self.mon,member_index=0,ready=True,
                     exp=281,moves=[dict(name='M',pp=3)])
        def step(key):
            if key:self.keys.append(key)
            return [party,menu,summary][len(self.keys)]
        result=perform(party,'details',None,None,step,lambda:False)
        self.assertEqual(self.keys,['A','A'])
        self.assertEqual(result['details'][0]['exp'],281)
        self.assertEqual(compact(result['state'])['moves'][0]['pp'],3)

    def test_no_details_in_battle(self):
        state=dict(scene='battle',party=[self.mon])
        x=perform(state,'details',None,None,self.fail,lambda:False)
        self.assertEqual(x['stop'],'not_ready')
