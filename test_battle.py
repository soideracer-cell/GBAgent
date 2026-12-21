import unittest
from battle_actions import advance_battle, select_battle


class BattleTests(unittest.TestCase):
    def setUp(self):
        self.moves=[dict(name='Scratch', pp=5),dict(name='Leer', pp=1)]
        self.state=dict(scene='battle', battle=dict(phase='招式',cursor=0,active=0,moves=self.moves))

    def test_switch_prompt(self):
        prompt=dict(phase='询问',prompt='替换精灵吗？',options=['是','否'],cursor=0)
        initial=dict(scene='battle',battle=prompt)
        keys=[]
        def press(key):
            keys.append(key)
            return dict(initial,battle=dict(prompt,cursor=1))
        self.assertEqual(select_battle(initial,'否',press,lambda:False)['stop'],'sent')
        self.assertEqual(keys,['DOWN','A'])
        self.assertEqual(select_battle(initial,'否',lambda k:initial,lambda:False)['stop'],'changed')

    def test_stat_pages(self):
        panel=dict(scene='battle',battle=dict(phase='等待或战斗文本',level_panel=True))
        keys=[]
        def step(key):
            keys.append(key)
            return self.state if len(keys)==92 else panel
        self.assertEqual(advance_battle(panel,step,lambda:False)['stop'],'decision')
        self.assertEqual(keys.count('A'),2)

    def test_evolution_waits_then_stops_at_choice(self):
        animation=dict(scene='evolution',text_box='animation')
        page=dict(animation,text_box='page_wait',last_text='进化成功')
        choice=dict(scene='choice',options=['是','否'])
        frames=iter([animation]*1801+[page]*3+[choice])
        keys=[]
        def step(key):
            keys.append(key)
            return next(frames)
        result=advance_battle(animation,step,lambda:False)
        self.assertEqual(result['state'],choice)
        self.assertEqual(result['dialogue'],['进化成功'])
        self.assertEqual([k for k in keys if k],['A'])

    def test_save_never_confirms_overwrite(self):
        choice=dict(scene='choice',prompt='覆盖原有进度吗？')
        def step(key):
            self.assertEqual(key,'')
            return choice
        self.assertEqual(advance_battle(dict(scene='saving'),step,lambda:False)['state'],choice)

    def test_command_draw_frame(self):
        command=dict(scene='battle',battle=dict(phase='指令'))
        wait=dict(scene='battle',battle=dict(phase='等待或战斗文本'))
        keys=[]
        def step(key):
            keys.append(key)
            return command
        self.assertEqual(advance_battle(wait,step,lambda:False)['state'],command)
        self.assertEqual(keys,['',''])

    def test_gender_symbols(self):
        from emerald import chinese
        self.assertEqual(chinese(bytes.fromhex('b6 b5 ff')),'♀♂')

    def test_control_codes(self):
        from emerald import chinese
        self.assertEqual(chinese(bytes.fromhex('a7 a5 b7 fc 0a fc 0b 60 01 ff')),'64元')

    def test_no_strategy(self):
        for phase in ('指令','招式','目标','询问'):
            self.state['battle']['phase']=phase
            result=advance_battle(self.state,self.fail,lambda:False)
            self.assertEqual(result['stop'],'decision')
            self.assertEqual(result['elapsed'],0)

    def test_no_fallback(self):
        self.moves[1]['pp']=0
        for name in ('Leer','Missing'):
            with self.assertRaises(ValueError):
                select_battle(self.state,name,self.fail,lambda:False)
        self.state['battle']['double']=True
        with self.assertRaises(ValueError):
            select_battle(self.state,'Scratch',self.fail,lambda:False)

    def doubles(self, cursor=1, active=2):
        b = dict(self.state['battle'],double=True,phase='目标',active=active,
                 allies=[0,2],opponents=[1,3],slots=[dict(hp=10) for _ in range(4)],
                 target=cursor,target_is_ally=cursor in (0,2))
        return dict(scene='battle',battle=b)

    def test_double_move_stops_at_target(self):
        state=self.doubles()
        command=dict(state['battle'],phase='指令',cursor=0,options=['战斗','背包','精灵','逃跑'])
        after=[dict(state,battle=dict(command,phase='招式')),state]
        keys=[]
        def press(key):
            keys.append(key)
            return after.pop(0)
        result=select_battle(dict(state,battle=command),'Scratch',press,lambda:False)
        self.assertEqual(result['state'],state)
        self.assertEqual(keys,['A','A'])

    def test_double_choose_second_past_ally(self):
        after=[self.doubles(0),self.doubles(3),self.doubles(1,0)]
        keys=[]
        def press(key):
            keys.append(key)
            return after.pop(0)
        self.assertEqual(select_battle(self.doubles(),'对手2',press,lambda:False)['stop'],'sent')
        self.assertEqual(keys,['RIGHT','RIGHT','A'])

    def test_double_ally_relative_to_actor(self):
        from battle_actions import battle_targets
        for active in (0,2):
            state=self.doubles(active=active)
            targets=battle_targets(state['battle'])
            self.assertEqual(targets['自己'],active)
            self.assertEqual(targets['队友'],2-active)
            keys=[]
            def press(key):
                keys.append(key)
                return self.doubles(2-active,active)
            self.assertEqual(select_battle(state,'队友',press,lambda:False)['stop'],'sent')
            self.assertEqual(keys,['RIGHT','A'])
            state['battle']['slots'][2-active]['hp']=0
            with self.assertRaises(ValueError):select_battle(state,'队友',self.fail,lambda:False)

    def test_double_stop_before_unintended_target(self):
        for state,reason in [(self.doubles(3,0),'changed'),(self.doubles(),'stalled')]:
            keys=[]
            def press(key):
                keys.append(key)
                return state
            self.assertEqual(select_battle(self.doubles(),'对手2',press,lambda:False)['stop'],reason)
            self.assertEqual(keys,['RIGHT'])
        state=self.doubles()
        state['battle']['slots'][1]['hp']=0
        with self.assertRaises(ValueError):
            select_battle(state,'对手1',self.fail,lambda:False)

    def test_changed_actor(self):
        keys=[]
        def press(k):
            keys.append(k)
            return dict(scene='battle',battle=dict(self.state['battle'],cursor=1,active=2))
        self.assertEqual(select_battle(self.state,'Leer',press,lambda:False)['stop'],'changed')
        self.assertEqual(keys,['RIGHT'])

    def test_wait_then_question(self):
        wait=dict(scene='battle',battle=dict(phase='等待或战斗文本',page_wait=True))
        keys=[]
        def step(k):
            keys.append(k)
            return wait if len(keys)<3 else dict(scene='battle',battle=dict(phase='询问'))
        self.assertEqual(advance_battle(wait,step,lambda:False)['stop'],'decision')
        self.assertEqual(keys,['','','A'])

    def test_interrupted(self):
        result=advance_battle(self.state,self.fail,lambda:True)
        self.assertEqual(result['stop'],'interrupted')

    def test_encounter_enters_without_input(self):
        keys=[]
        frames=iter([dict(scene='special'), self.state])
        def step(key):
            keys.append(key)
            return next(frames)
        x=advance_battle(dict(scene='encounter'), step, lambda:False)
        self.assertEqual(x['stop'],'decision')
        self.assertEqual(keys,['',''])

    def test_menu_fade(self):
        keys=[]
        def step(key):
            keys.append(key)
            return dict(scene='field_return' if len(keys)<55 else 'field')
        result=advance_battle(dict(scene='field_return'),step,lambda:False)
        self.assertEqual(result['stop'],'field')
        self.assertEqual(keys,['']*55)

    def test_return_stops_at_story(self):
        keys=[]
        frames=iter([dict(scene='field'),dict(scene='dialogue')])
        def step(key):
            keys.append(key)
            return next(frames)
        x=advance_battle(dict(scene='battle_return'),step,lambda:False)
        self.assertEqual(x['stop'],'dialogue')
        self.assertEqual(keys,['',''])

    def test_sound_cue_is_not_text(self):
        from emerald import chinese
        self.assertEqual(chinese(bytes([0xfc,0x10,0x11,0,0xbb,0xff])), 'A')
