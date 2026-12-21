import unittest
from dialogue import converse, MAX_FRAMES

FIELD = dict(scene='field', text_box='unknown', last_text='old')
WAIT = dict(scene='dialogue', text_box='page_wait', last_text='hello')
ACTIVE = dict(scene='dialogue', text_box='active', last_text='he')


class DialogueTests(unittest.TestCase):
    def run_steps(self, initial, states, op='advance', cancel=None):
        self.keys = []
        def step(key):
            self.keys.append(key)
            return states[min(len(self.keys), len(states))-1]
        return converse(op, initial, step, lambda: len(self.keys) == cancel)

    def test_item_message_never_confirms_next_choice(self):
        for scene,box,key in [('party','item_message','B'),('bag','sale_message','A'),
                              ('shop_buy','purchase_message','A')]:
            result=self.run_steps(dict(scene=scene,text_box=box),
                                  [dict(scene=scene,stable=True,confirm=['是','否'])])
            self.assertEqual(self.keys,[key])
            self.assertEqual(result['stop'],'message_complete')

    def test_healing_gap(self):
        busy=dict(FIELD,script_idle=False,text_box='script_busy')
        end=dict(WAIT,text_box='end_wait')
        result=self.run_steps(busy,[busy]*120+[end]*3+[busy]*90+[dict(scene='choice')])
        self.assertEqual(result['stop'],'choice')
        self.assertEqual([k for k in self.keys if k],['B'])
        self.assertEqual(result['dialogue'],['hello'])

    def test_talk(self):
        result = self.run_steps(FIELD, [ACTIVE, WAIT, WAIT, WAIT, dict(FIELD,last_text='hello')], 'talk')
        self.assertEqual(result['dialogue'], ['hello'])
        self.assertEqual(result['stop'], 'field')
        self.assertEqual(self.keys, ['A', '', '', '', 'A'] + [''] * 8)

    def test_never_confirm(self):
        for scene in ('choice', 'menu', 'battle', 'special'):
            result = self.run_steps(WAIT, [WAIT, dict(scene=scene)])
            self.assertEqual(result['stop'], scene)
            self.assertNotIn('A', self.keys)

    def test_unchanged_field(self):
        self.assertEqual(self.run_steps(FIELD, [FIELD])['elapsed'], 0)
        result = self.run_steps(FIELD, [FIELD], 'talk')
        self.assertEqual(result['dialogue'], [])
        self.assertEqual(self.keys.count('A'), 1)

    def test_limits(self):
        self.assertEqual(self.run_steps(WAIT, [WAIT])['stop'], 'stalled')
        self.assertEqual(self.keys.count('A'), 1)
        self.assertEqual(self.run_steps(ACTIVE, [ACTIVE])['elapsed'], MAX_FRAMES)
        self.assertNotIn('A', self.keys)
        self.assertEqual(self.run_steps(WAIT, [WAIT], cancel=2)['stop'], 'interrupted')
        self.assertNotIn('A', self.keys)

    def test_wait_reasons(self):
        self.assertEqual(self.run_steps(WAIT,[WAIT])['reason'],'page_not_advanced')
        for state,reason in [(ACTIVE,'no_visible_change'),(dict(ACTIVE,printing=True),'text_printing'),
                             (dict(FIELD,script_idle=False,text_box='script_busy'),'script_busy'),
                             (dict(scene='intro_animation'),'animation'),
                             (dict(scene='battle',battle=dict(phase='等待或战斗文本',unrecognized_prompt=True)),
                              'unrecognized_prompt')]:
            result=self.run_steps(state,[state])
            self.assertEqual(result['reason'],reason)
            self.assertEqual(result['unchanged_frames'],MAX_FRAMES)
            self.assertFalse(any(self.keys))

    def test_settling_does_not_confirm(self):
        for scene in ('bag','party','field','choice'):
            result=self.run_steps(dict(scene=scene,stable=False),[dict(scene=scene,stable=True)])
            self.assertEqual(result['stop'],scene)
            self.assertEqual(self.keys,[''])

    def test_end_wait(self):
        end = dict(WAIT, text_box='end_wait')
        result = self.run_steps(end, [end, end, FIELD, FIELD, ACTIVE, WAIT, dict(scene='choice')])
        self.assertEqual(self.keys.count('B'), 1)
        self.assertNotIn('A', self.keys)
        self.assertEqual(result['stop'], 'choice')

    def test_resume(self):
        more = dict(WAIT, last_text='hello world')
        result = self.run_steps(WAIT, [WAIT, WAIT, ACTIVE, more, dict(scene='choice')])
        self.assertEqual(result['dialogue'], ['world'])

    def test_resume_mid_word(self):
        initial = dict(ACTIVE, printing=True)
        states = iter([WAIT, dict(scene='choice')])
        result = converse('advance',initial,lambda key: next(states),lambda:False,resumed=True)
        self.assertEqual(result['dialogue'], ['llo'])
        fresh = self.run_steps(initial,[WAIT,dict(scene='choice')])
        self.assertEqual(fresh['dialogue'], ['hello'])

    def test_completion_requires_idle_script(self):
        for idle in (False, True):
            result = self.run_steps(WAIT, [dict(FIELD, script_idle=idle)])
            self.assertEqual(bool(result.get('dialogue_complete')), idle)
