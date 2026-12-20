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

    def test_distinct_question_survives(self):
        state = dict(scene='choice',last_text='Continue?',speaker='Sam')
        result = present('advance', dict(state=state,dialogue=['Ready.']))
        self.assertEqual(result['state']['last_text'], 'Continue?')
        self.assertEqual(result['state']['speaker'], 'Sam')
