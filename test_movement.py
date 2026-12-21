import unittest
from movement import travel, route


class MovementTests(unittest.TestCase):
    def setUp(self):
        self.state = dict(scene='field', map='a', x=0, y=0, facing='UP')
        self.grid = dict(origin=[0,0], rows=['@.N', '...'], actors={(2,0): 1})
        self.keys = []

    def run_move(self, after, grid=None):
        def press(key, frames, rest):
            self.keys.append(key)
            return after
        return travel(self.state, self.grid, (2,0), True, lambda v: grid or self.grid,
                      press, lambda: False)

    def test_retry_once(self):
        grid=dict(origin=[0,0],rows=['@.'])
        for success in (True,False):
            keys=[]
            def press(key,frames,rest):
                keys.append(key)
                return dict(self.state,x=int(success and len(keys)==3))
            result=travel(self.state,grid,(1,0),False,lambda v:grid,press,lambda:False)
            self.assertEqual(keys,['RIGHT','','RIGHT'])
            self.assertEqual(result['stop'],'reached' if success else 'blocked')

    def test_counter(self):
        grid=dict(self.grid,rows=['@#N'],counters=[(1,0)])
        self.assertEqual(route(self.state,grid,(2,0),True),[])
        with self.assertRaises(ValueError):
            route(self.state,dict(grid,counters=[]),(2,0),True)

    def test_avoid_exit(self):
        self.grid['exits'] = [(1,0)]
        self.assertEqual(route(self.state,self.grid,(2,0),True), ['DOWN','RIGHT','RIGHT'])
        self.assertEqual(route(self.state,self.grid,(1,0)), ['RIGHT'])

    def test_moving_target(self):
        result = self.run_move(dict(self.state,x=1),dict(self.grid, actors={}))
        self.assertEqual(result['stop'],'target_moved')
        self.assertEqual(self.keys,['RIGHT'])

    def test_battle(self):
        self.assertEqual(self.run_move(dict(scene='battle'))['stop'],'battle')
        self.assertEqual(self.keys,['RIGHT'])

    def test_face_only(self):
        self.state['x']=1
        result = self.run_move(dict(self.state,facing='RIGHT'))
        self.assertTrue(result['reached'])
        self.assertEqual(self.keys,['RIGHT'])

    def test_height(self):
        self.grid['heights']=[[1,2,1],[1,1,1]]
        self.assertEqual(route(self.state,self.grid,(2,0),True), ['DOWN','RIGHT','RIGHT'])

    def test_requested_exit(self):
        self.grid['exits'] = [(1,0)]
        for scene in ['field','dialogue']:
            after = dict(self.state, map='b', scene=scene)
            result = travel(self.state,self.grid,(1,0),False,lambda v:self.grid,
                            lambda *args:after,lambda:False)
            self.assertTrue(result['transitioned'])
            self.assertTrue(result['reached'])
            self.assertEqual(result['stop'], 'map_changed' if scene=='field' else scene)

    def test_unexpected_exit(self):
        result = self.run_move(dict(self.state,map='b'))
        self.assertFalse(result['reached'])
        self.assertEqual(result['stop'],'map_changed')

    def test_grass_detour(self):
        grid = dict(origin=[0,0], rows=['@G.', '...'])
        self.assertEqual(route(self.state,grid,(2,0)),['RIGHT','RIGHT'])
        self.assertEqual(route(self.state,grid,(2,0),avoid_grass=True),
                         ['DOWN','RIGHT','RIGHT','UP'])
        with self.assertRaises(ValueError):
            route(self.state,grid,(1,0),avoid_grass=True)

    def test_encounter_stops_before_next_step(self):
        grid = dict(origin=[0,0],rows=['@GG'])
        def press(key, frames, rest):
            self.keys.append(key)
            return dict(self.state,scene='encounter',x=1)
        x=travel(self.state,grid,(2,0),False,self.fail,press,lambda:False)
        self.assertEqual(x['stop'],'encounter')
        self.assertEqual(self.keys,['RIGHT'])
