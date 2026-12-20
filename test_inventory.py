import unittest
from inventory import find_item, POCKETS


class ItemTests(unittest.TestCase):
    def setUp(self):
        self.keys=[]
        self.initial=dict(scene='bag', ready=True, pocket=POCKETS[0], cursor=0,
                          items=[dict(name='Berry',count=1),dict(name='Potion',count=2)])

    def run_find(self, target, next_state, cancel=None):
        def step(key):
            self.keys.append(key)
            return next_state
        return find_item(self.initial,target,step,lambda:len(self.keys)==cancel)

    def test_find_no_confirm(self):
        after=dict(self.initial,cursor=1)
        result=self.run_find('Potion',after)
        self.assertEqual(result['stop'],'found')
        self.assertEqual([k for k in self.keys if k],['DOWN'])

    def test_interrupt(self):
        result=self.run_find('Other',self.initial,cancel=3)
        self.assertEqual(result['stop'],'interrupted')
        self.assertEqual(self.keys,['RIGHT','',''])

    def test_unknown_or_busy(self):
        for state in [dict(self.initial,scene='bag_actions'),dict(self.initial,ready=False)]:
            self.assertEqual(find_item(state,'Berry',self.fail,lambda:False)['stop'],'not_ready')

    def test_changed_during_search(self):
        result=self.run_find('Other',dict(scene='choice'))
        self.assertEqual(result['stop'],'changed')
        self.assertEqual(self.keys,['RIGHT'])

    def test_ambiguous(self):
        self.initial['items']*=2
        self.assertEqual(self.run_find('Berry',self.initial)['stop'],'ambiguous')
        self.assertFalse(self.keys)

    def test_invalid(self):
        for name in [None,'',' ']:
            with self.assertRaises(ValueError):
                self.run_find(name,self.initial)
        self.assertFalse(self.keys)
