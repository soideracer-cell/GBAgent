import unittest
from movement import travel, route, TerrainMemory, stride_input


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

    def test_stride_releases_on_displacement(self):
        def step(key):
            self.keys.append(key)
            return dict(self.state,x=int(len(self.keys)>=9))
        frames=stride_input(self.state,'RIGHT',11,29,step,lambda:len(self.keys)==24,lambda:False)
        self.assertEqual(frames,(9,16))
        self.assertEqual(self.keys,['RIGHT']*9+['']*16)

    def test_stride_stops_on_encounter_or_pause(self):
        for event in ('encounter','pause'):
            self.keys.clear()
            def step(key):
                self.keys.append(key)
                return dict(self.state,scene='encounter' if event=='encounter' else 'field')
            stride_input(self.state,'UP',11,29,step,self.fail,lambda:bool(self.keys))
            self.assertEqual(self.keys,['UP'])

    def test_jump_is_one_way_and_checks_landing(self):
        grid=dict(origin=[0,0],rows=['@','v','.'])
        self.assertEqual(route(self.state,grid,(0,2)),['DOWN'])
        for symbol in ('N','#','~','G'):
            with self.assertRaises(ValueError):
                route(self.state,dict(grid,rows=['@','v',symbol]),(0,2),avoid_grass=True)
        with self.assertRaises(ValueError):
            route(dict(self.state,y=2),dict(grid,rows=['.','v','@']),(0,0))

    def test_door_only_from_below(self):
        grid=dict(origin=[0,0],rows=['@D','..'],exits=[(1,0)])
        self.assertEqual(route(self.state,grid,(1,0)),['DOWN','RIGHT','UP'])
        self.assertEqual(route(self.state,grid,(1,1)),['DOWN','RIGHT'])

    def test_memory_survives_restart_without_npcs(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as root:
            memory=TerrainMemory(Path(root),set())
            remote=dict(origin=[1,0],rows=['N.'],exits=[],ground={(1,0):('.',3),(2,0):('G',3)})
            memory.observe(self.state,remote)
            memory.flush()
            memory=TerrainMemory(Path(root),set())
            grid=memory.observe(self.state,dict(origin=[0,0],rows=['@'],exits=[],ground={(0,0):('.',3)}))
            self.assertEqual(route(self.state,grid,(2,0)),['RIGHT','RIGHT'])
            with self.assertRaisesRegex(ValueError,'避草'):
                route(self.state,grid,(2,0),avoid_grass=True)
            with self.assertRaisesRegex(ValueError,'未探索'):
                route(self.state,grid,(3,0))
            with self.assertRaises(ValueError):
                route(self.state,dict(grid,rows=['@N']),(2,0))

    def test_known_height_and_exit_are_respected(self):
        for middle,reason in [('.', '高度差'),('~','水面')]:
            grid=dict(origin=[0,0],rows=['@'],heights=[[3]],
                      known={(1,0):(middle,1,False),(2,0):('.',1,False)})
            with self.assertRaisesRegex(ValueError,reason):
                route(self.state,grid,(2,0))
        grid['known'][1,0]=('.',3,True)
        with self.assertRaisesRegex(ValueError,'出口'):
            route(self.state,grid,(2,0))

    def test_legacy_footprints_are_not_assumed_grass_free(self):
        grid=dict(origin=[0,0],rows=['@'],known={(1,0):('F',0,False)})
        self.assertEqual(route(self.state,grid,(1,0)),['RIGHT'])
        with self.assertRaises(ValueError):
            route(self.state,grid,(1,0),avoid_grass=True)

    def test_live_obstruction_stops_long_route(self):
        grid=dict(origin=[0,0],rows=['@.'],known={(2,0):('.',0,False)})
        def press(key,*args):
            self.keys.append(key)
            return dict(self.state,x=1)
        result=travel(self.state,grid,(2,0),False,lambda v:dict(grid,rows=['.@N']),press,lambda:False)
        self.assertEqual(self.keys,['RIGHT'])
        self.assertEqual(result['stop'],'no_route')
        self.assertIn('占据',result['reason'])
