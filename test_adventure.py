import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from adventure import Adventure, Commentary, recall


def battle(hp=21, enemy_hp=32):
    return dict(scene='battle', map='A', frame=7,
                party=[dict(name='小火',level=15,hp=hp)],
                battle=dict(phase='指令',player=dict(name='小火',level=15,hp=hp),
                            opponent=dict(name='岩石',hp=enemy_hp,max_hp=32)))


class AdventureTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.book = Adventure(self.folder)

    def test_public_remarks_stay_out_of_memory(self):
        feed=Commentary(self.folder)
        for i in range(8):
            feed.publish(f"第{i}场")
        self.assertEqual([x['text'] for x in Commentary(self.folder).lines],
                         [f"第{i}场" for i in range(2,8)])
        self.assertFalse((self.folder/'plans.jsonl').exists())
        self.assertFalse(Adventure(self.folder).query('context')['notes'])

    def test_invalid_remarks(self):
        for value in (None,'  ',123,'x'*121,'bad\x00'):
            with self.assertRaises(ValueError):Commentary.clean(value)
        self.assertEqual(Commentary.clean(' 一句\n 话 '),'一句 话')
        (self.folder/'commentary.json').write_text('{')
        self.assertEqual(Commentary(self.folder).lines,[])

    def test_correct_legacy_review(self):
        path=self.folder/'plans.jsonl'
        path.write_text(json.dumps(dict(category='review',note='..',map='A'))+'\n')
        b=Adventure(self.folder)
        b.query('edit','corrected','1')
        self.assertEqual(Adventure(self.folder).last_note['A',None]['note'],'corrected')
        b.query('delete',target='1')
        self.assertEqual(b.query('review','new')['entry']['note_id'],2)
        replay=Adventure(self.folder)
        self.assertNotIn(('A',None),replay.last_note)
        self.assertEqual([n['note'] for n in replay.notes],['new'])
        with self.assertRaises(ValueError):replay.query('delete',target='1')

    def start(self):
        self.book.ingest(dict(op='advance',dialogue=['与馆主甲的\n对战开始了。']),battle())

    def lose(self):
        self.book.ingest(dict(op='advance',dialogue=['已有队员倒下。','已经没有可用的精灵了。']),
                         dict(scene='special',frame=10))

    def test_loss_across_restart_and_no_duplicate(self):
        self.start()
        self.book.ingest(dict(op='boot'),dict(scene='party',frame=8))
        self.book.ingest(dict(op='advance',dialogue=['对方的岩石使用\n落石！']),battle(10,19))
        self.lose()
        self.lose()
        self.assertEqual(len(self.book.battles),1)
        self.assertEqual(self.book.battles[0]['trainer'],'馆主甲')
        self.assertIn('21→10',self.book.battles[0]['sample'])
        self.assertIn('落石',self.book.take_hints()[0])
        self.assertFalse(self.book.take_hints())

    def test_party_faint_is_not_always_a_loss(self):
        self.start()
        v=battle(0)
        v['party'].append(dict(name='伙伴',level=3,hp=8))
        self.book.ingest(dict(op='press'),v)
        self.assertFalse(self.book.battles)
        self.book.ingest(dict(op='advance'),battle(0))
        self.assertEqual(self.book.battles[0]['result'],'defeat')

    def test_load_cuts_battle(self):
        self.start()
        self.book.ingest(dict(op='load'),dict(scene='field',map='B',frame=1))
        self.lose()
        self.assertFalse(self.book.battles)
        self.assertEqual(self.book.milestones[-1]['kind'],'restore')

    def test_review_after_return_to_center_and_reentry(self):
        self.start()
        self.lose()
        self.book.take_hints()
        self.book.ingest(dict(op='press'),dict(scene='field',map='B'))
        note=self.book.query('review','换首发')
        self.assertEqual(note['entry']['map'],'A')
        self.book.ingest(dict(op='press'),dict(scene='field',map='A'))
        self.assertIn('换首发',self.book.take_hints()[0])
        self.start()
        self.assertEqual(self.book.take_hints(),[])
        self.lose()
        self.assertIn('2次',self.book.take_hints()[0])

    def test_legacy_plans_and_status_replay(self):
        (self.folder/'plans.jsonl').write_text('{"category":"task","note":"old"}\n',encoding='utf8')
        b=Adventure(self.folder)
        b.query('promise','交还')
        b.query('update','交还物品','2')
        b.query('done',target='1')
        b.query('abandon',target='2')
        self.assertEqual(recall(self.folder)['tasks'],[])
        b.query('reopen',target='2')
        self.assertEqual(recall(self.folder)['tasks'][0]['note'],'交还物品')
        self.assertEqual(len(recall(self.folder,'tasks')['tasks']),2)
        with self.assertRaises(ValueError):b.query('update','x','99')

    def test_projection_does_not_publish_private_diary(self):
        self.book.query('goal','挑战')
        self.book.query('diary','私人经历')
        brief=(self.folder/'adventure-brief.json').read_text('utf8')
        self.assertIn('挑战',brief)
        self.assertNotIn('私人经历',brief)

    def test_rebuild_once_without_replaying_hints(self):
        with (self.folder/'events.jsonl').open('w',encoding='utf8') as f:
            for v in [battle(),battle(0)]:
                print(json.dumps(dict(action=dict(op='advance'),state=v)),file=f)
            print('{invalid',file=f)
        b=Adventure(self.folder)
        with patch.object(Path,'open',side_effect=AssertionError):
            self.assertEqual(b.query()['skipped'],1)
            self.assertEqual(b.query('battles',target='岩石')['count'],1)
            self.assertFalse(b.take_hints())

    def test_wild_and_shop(self):
        self.book.ingest(dict(op='advance',dialogue=['野生的岩石出现了。']),battle())
        self.book.ingest(dict(op='advance',dialogue=['岩石被收服了。']),dict(scene='choice'))
        self.book.ingest(dict(op='talk',x=1,y=2),dict(scene='shop',map='C'))
        world=self.book.query('world')
        self.assertEqual(world['wild']['A']['岩石'],1)
        self.assertIn('商店',world['places']['C'])
        self.assertEqual(world['contacts']['C'],[(1,2)])
        self.assertEqual(self.book.battles[0]['result'],'caught')
