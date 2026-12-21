import unittest
from presentation import present


class CompactConversationTests(unittest.TestCase):
    def test_matching_prompt_only_once(self):
        state = dict(scene='choice', last_text='Continue?', options=['yes','no'], cursor=1)
        result = present('talk', dict(state=state, dialogue=['Continue?']))
        self.assertNotIn('last_text', result['state'])
        self.assertEqual(result['state']['options'], ['yes','no'])
        self.assertEqual(result['state']['cursor'], 1)
        self.assertEqual(state['last_text'], 'Continue?')

    def test_move_replacement_details(self):
        state=dict(scene='summary',frame=1,cursor=2,moves=[1,2,3,4],new_move=dict(name='音速拳'))
        self.assertEqual(present('observe',state),{k:v for k,v in state.items() if k!='frame'})

    def test_frame_comparison(self):
        shot=dict(path='a.png',frame=42)
        self.assertEqual(present('screenshot',shot),shot)
        state=dict(scene='field',frame=42,owner='agent',paused=False,realtime=True)
        self.assertEqual(present('observe',state),state)

    def test_distinct_question_survives(self):
        state = dict(scene='choice',last_text='Continue?',speaker='Sam')
        result = present('advance', dict(state=state,dialogue=['Ready.']))
        self.assertEqual(result['state']['last_text'], 'Continue?')
        self.assertEqual(result['state']['speaker'], 'Sam')
