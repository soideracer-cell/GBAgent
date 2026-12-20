import unittest
from wall_clock import set_clock, minutes, MAX_FRAMES


class ClockTests(unittest.TestCase):
    def test_format(self):
        for value in ['24:00', '12:60', '1:00', '01:3', None]:
            with self.assertRaises(ValueError):
                minutes(value)

    def test_midnight_and_release(self):
        for a, b, key in [('23:59', '00:00', 'RIGHT'), ('00:00', '23:59', 'LEFT')]:
            keys = []
            def step(k):
                keys.append(k)
                return dict(scene='clock', time=b, ready=not k)
            result = set_clock(dict(scene='clock', time=a, ready=True), b, step, lambda: False)
            self.assertEqual(keys, [key, ''])
            self.assertEqual(result['stop'], 'adjusted')

    def test_no_confirmation(self):
        def reject(key):
            self.fail(key)
        for state, stop in [(dict(scene='choice'), 'not_ready'),
                            (dict(scene='clock', time='02:00', ready=True), 'adjusted')]:
            self.assertEqual(set_clock(state, '02:00', reject, lambda: False)['stop'], stop)

    def test_bounds(self):
        state = dict(scene='clock', time='10:00', ready=True)
        x = set_clock(state, '11:00', lambda key: state, lambda: False)
        self.assertEqual((x['elapsed'], x['stop']), (MAX_FRAMES, 'limit'))
        self.assertEqual(set_clock(state, '11:00', lambda key: state, lambda: True)['elapsed'], 0)
        self.assertEqual(set_clock(state, '11:00', lambda key: dict(scene='choice'), lambda: False)['stop'], 'changed')
