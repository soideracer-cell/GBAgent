import json
import tempfile
import unittest
from pathlib import Path

from navigation import navigate, waypoint
from atlas import transitions, atlas


class NavigationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.log = self.folder/'events.jsonl'
        self.start = dict(scene='field', map='a', x=0, y=0, frame=10)
        self.end = dict(self.start, map='b', frame=90)
        self.keys = []
        self.write(depart=['a',0,0,10])

    def write(self, **params):
        events = [dict(action=dict(op='load'), state=self.start),
                  dict(action=dict(op='press',key='RIGHT',**params), state=self.end)]
        self.log.write_text(''.join(json.dumps(e)+'\n' for e in events))

    def run_route(self, after, cancel=False):
        def press(key, frames, rest):
            self.keys.append(key)
            return after
        grid = dict(rows=['@.'],origin=[0,0])
        return navigate(self.folder, set(), self.start, 'b', lambda v:grid, press,
                        lambda: cancel and bool(self.keys))

    def test_first_return_requires_paired_warp_and_checks_arrival(self):
        event=dict(action=dict(op='press',key='UP',depart=['a',0,0,10]),state=self.end)
        self.log.write_text(json.dumps(event))
        def run(exits,after):
            def press(key,frames,rest):
                if key:self.keys.append(key)
                return after
            return navigate(self.folder,set(),self.end,'a',
                            lambda s:dict(origin=[0,0],rows=['@.'],exits=exits),
                            press,lambda:False)
        self.assertEqual(run([(0,0)],self.start)['stop'],'no_route')
        self.assertFalse(self.keys)
        pair=[(0,0),(1,0)]
        self.assertEqual(run(pair,dict(self.start,map='c'))['stop'],'unexpected_map')
        self.assertEqual(run(pair,dict(self.start,x=4))['stop'],'unexpected_arrival')
        self.assertEqual(run(pair,self.start)['stop'],'reached')
        self.assertEqual(self.keys,['DOWN']*3)

    def test_old_records(self):
        self.write()
        self.assertEqual(len(list(transitions(self.log))), 1)
        self.assertEqual(self.run_route(self.end)['stop'], 'no_route')
        self.assertFalse(self.keys)

    def test_long_press(self):
        self.write(depart=['a',0,0,10], frames=50)
        self.assertEqual(self.run_route(self.end)['stop'], 'no_route')
        self.assertFalse(self.keys)

    def test_events(self):
        for reason in ('battle','dialogue','choice'):
            self.keys.clear()
            result = self.run_route(dict(self.end, scene=reason))
            self.assertEqual(result['stop'],reason)
            self.assertFalse(result['reached'])
            self.assertEqual(self.keys,['RIGHT'])

    def test_interrupted(self):
        self.assertEqual(self.run_route(self.end,True)['stop'],'interrupted')
        self.assertEqual(self.keys,['RIGHT'])

    def test_wrong_exit(self):
        self.assertEqual(self.run_route(dict(self.end,map='c'))['stop'],'unexpected_map')
        self.assertEqual(self.keys,['RIGHT'])

    def test_waypoint(self):
        grid = dict(rows=['@..'],origin=[0,0])
        seen = {('a',i,0) for i in range(7)}
        self.assertEqual(waypoint(self.start,grid,(6,0),seen), (2,0))
        seen.remove(('a',4,0))
        self.assertIsNone(waypoint(self.start,grid,(6,0),seen))

    def test_reachable_is_directed(self):
        def destinations(source):
            return atlas(self.folder, source, position=(0,0), precise=True)['reachable']
        self.assertEqual(destinations('a'), ['b'])
        self.assertEqual(destinations('b'), [])
        self.write()
        self.assertEqual(destinations('a'), [])
