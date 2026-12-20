import struct
import unittest
from opening import opening
from dialogue import converse


class OpeningTests(unittest.TestCase):
    def setUp(self):
        self.r=bytearray(262144)
        self.iw=bytearray(32768)

    def menu(self, task):
        struct.pack_into('<IB',self.iw,0x5e00,task,1)
        return opening(0x802f6b1,{task},self.iw,self.r)

    def test_no_inferred_save_options(self):
        self.assertNotIn('options',self.menu(0x803024d))
        self.iw[0x5e20]=2
        self.assertEqual(self.menu(0x803024d)['options'],['新游戏','设置'])
        self.iw[0x5e08]=1
        self.assertNotIn('options',self.menu(0x803024d))

    def test_start_after_fade(self):
        for cb,task,scene in [(0x816cc01,0x816d191,'opening'),(0x80aab2d,0x80aad65,'title')]:
            self.r[0x37fdb]=128
            self.assertEqual(opening(cb,{task},self.iw,self.r)['scene'],'intro_animation')
            self.r[0x37fdb]=0
            self.assertEqual(opening(cb,{task},self.iw,self.r)['scene'],scene)

    def test_wait_only_to_decision(self):
        for task in (0x8030e39,0x8031189):
            choice=self.menu(task)
            keys=[]
            def step(key):
                keys.append(key)
                return choice
            x=converse('advance',self.menu(0x8030e09),step,lambda:False)
            self.assertEqual(keys,[''])
            self.assertEqual(x['stop'],'choice')

    def test_unknown_stops(self):
        self.assertFalse(self.menu(0x1234567))
        x=converse('advance',dict(scene='intro_or_transition'),self.fail,lambda:False)
        self.assertEqual(x['elapsed'],0)
