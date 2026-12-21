import unittest
from menu_action import select_option


class MenuTests(unittest.TestCase):
    def setUp(self):
        self.state = dict(scene='menu', options=['bag', 'save', 'exit'], cursor=0)
        self.keys = []

    def select(self, after, target='exit', interrupted=lambda: False):
        def press(key):
            self.keys.append(key)
            return after[len(self.keys)-1]
        return select_option(self.state, target, press, interrupted)

    def test_inventory_selection(self):
        self.state=dict(scene='bag',ready=True,bag_mode=1,cursor=0,
                        items=[dict(name='疗伤药'),dict(name='防御盾')])
        actions=dict(scene='bag_actions',columns=1,options=['使用','取消'],action_cursor=1)
        self.assertEqual(self.select([dict(self.state,cursor=1),actions],'防御盾')['stop'],'sent')
        self.assertEqual(self.keys,['DOWN','A'])
        self.keys.clear()
        self.state=actions
        self.select([dict(actions,action_cursor=0),dict(scene='battle')],'使用')
        self.assertEqual(self.keys,['UP','A'])

    def test_shop_quantity_stops_before_confirmation(self):
        self.state=dict(scene='shop_buy',cursor=0,quantity=1)
        confirm=dict(scene='shop_buy',confirm=['是','否'],confirm_cursor=0)
        self.assertEqual(self.select([dict(self.state,quantity=2),confirm],'2')['state'],confirm)
        self.assertEqual(self.keys,['UP','A'])

    def test_shop_changed_list(self):
        self.state=dict(scene='shop_buy',cursor=0,items=[dict(name='a'),dict(name='b')])
        self.assertEqual(self.select([dict(self.state,cursor=1,items=[])],'b')['stop'],'changed')
        self.assertEqual(self.keys,['DOWN'])

    def test_changed_question_does_not_confirm(self):
        self.state=dict(scene='choice',options=['是','否'],cursor=0,prompt='保存游戏进度')
        result=self.select([dict(self.state,cursor=1,prompt='覆盖原有进度吗？')],'否')
        self.assertEqual(result['stop'],'changed')
        self.assertEqual(self.keys,['DOWN'])

    def test_close_bag_uses_one_cancel(self):
        for mode,scene in [(0,'menu'),(1,'battle')]:
            self.keys.clear()
            self.state=dict(scene='bag',ready=True,stable=True,bag_mode=mode,items=[dict(name='合上背包')])
            result=self.select([dict(scene=scene)],'合上背包')
            self.assertEqual(result['stop'],'sent')
            self.assertEqual(self.keys,['B'])

    def test_close_bag_requires_a_ready_list(self):
        bag=dict(scene='bag',ready=True,stable=True,bag_mode=0,items=[dict(name='合上背包')])
        for change in [dict(ready=False),dict(stable=False),dict(bag_mode=2),dict(items=[])]:
            self.state=dict(bag,**change)
            self.assertEqual(self.select([],'合上背包')['stop'],'not_ready')
        self.state=bag
        self.assertEqual(self.select([],'合上背包',lambda:True)['stop'],'interrupted')
        self.assertFalse(self.keys)

    def test_sale_quantity_and_price_are_separate(self):
        self.state=dict(scene='bag',bag_mode=3,trade='sell',cursor=0,ready=False,
                        stable=True,quantity=1,items=[dict(name='球',count=3)])
        with self.assertRaises(ValueError):self.select([],'4')
        offer=dict(self.state,confirm=['是','否'],confirm_cursor=0,prompt='200元')
        del offer['quantity']
        self.select([dict(self.state,quantity=2),offer],'2')
        self.assertEqual(self.keys,['UP','A'])
        self.keys.clear()
        self.state=offer
        self.assertEqual(self.select([dict(offer,confirm_cursor=1,prompt='300元')],'否')['stop'],'changed')
        self.assertEqual(self.keys,['DOWN'])

    def test_shop_confirmation(self):
        self.state=dict(scene='shop_buy',confirm=['是','否'],confirm_cursor=0,cursor=5)
        after=dict(scene='shop_buy',cursor=5)
        result=self.select([dict(self.state,confirm_cursor=1),after],'否')
        self.assertEqual(self.keys,['DOWN','A'])
        self.assertEqual(result['state'],after)

    def test_shop_exit(self):
        self.state=dict(scene='shop',cursor=0,options=['购买','出售','离开'])
        self.assertEqual(self.select([dict(scene='dialogue')],'离开')['stop'],'sent')
        self.assertEqual(self.keys,['B'])

    def test_confirm_once(self):
        result = self.select([dict(self.state, cursor=1), dict(self.state, cursor=2), dict(scene='field')])
        self.assertEqual(self.keys, ['DOWN', 'DOWN', 'A'])
        self.assertEqual(result['stop'], 'sent')

    def test_guard(self):
        for state in [self.state, dict(self.state, scene='choice'), dict(self.state, options=['x'])]:
            self.keys.clear()
            self.select([state])
            self.assertEqual(self.keys, ['DOWN'])

    def test_takeover(self):
        result = self.select([dict(self.state, cursor=1)], 'save', lambda: bool(self.keys))
        self.assertEqual(result['stop'], 'interrupted')
        self.assertEqual(self.keys, ['DOWN'])

    def test_invalid_target(self):
        with self.assertRaises(ValueError):
            self.select([], 'missing')
        self.assertFalse(self.keys)
