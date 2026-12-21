import unittest
from presentation import present, live_view


class BroadcastTests(unittest.TestCase):
    def test_only_public_fields_and_latest_remark(self):
        state=dict(frame=10, scene='field', map='private', last_text='private',
                   party=[dict(name='A',level=5,hp=4,max_hp=6,moves=['private'])]*7)
        view=live_view(state,[dict(text='private'),dict(text='hello')],'agent',False,2,0,48000)
        self.assertEqual(view['remark'],'hello')
        self.assertNotIn('private',str(view))
        self.assertEqual(len(view['party']),6)

    def test_before_first_frame(self):
        view=live_view(None,[],'human',True,1,0,48000)
        self.assertEqual(view['party'],[])
        self.assertEqual(view['remark'],'')


class CompactConversationTests(unittest.TestCase):
    def test_matching_prompt_only_once(self):
        state = dict(scene='choice', last_text='Continue?', options=['yes','no'], cursor=1)
        result = present('talk', dict(state=state, dialogue=['Continue?']))
        self.assertNotIn('last_text', result['state'])
        self.assertEqual(result['state']['options'], ['yes','no'])
        self.assertEqual(result['state']['cursor'], 1)
        self.assertEqual(state['last_text'], 'Continue?')

    def test_stability_is_conservative(self):
        from presentation import stable_screen
        for state in [dict(scene='field',script_idle=False),dict(scene='field',script_idle=True,warping=True),
                      dict(scene='special'),dict(scene='choice',ready=False,options=['是'],cursor=0),
                      dict(scene='battle',battle=dict(phase='等待或战斗文本'))]:
            self.assertFalse(stable_screen(state))
        self.assertTrue(stable_screen(dict(scene='party_actions',ready=False,options=['概况'])))
        self.assertTrue(stable_screen(dict(scene='dialogue',text_box='page_wait')))
        self.assertTrue(stable_screen(dict(scene='battle',battle=dict(phase='指令'))))
        self.assertFalse(present('observe',dict(scene='field',stable=False,frame=1))['stable'])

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
