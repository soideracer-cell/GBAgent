import unittest
from naming import type_name, position


class NamingTests(unittest.TestCase):
    def setUp(self):
        self.state = dict(scene='naming', name='A', cursor=[0, 0], page='upper', ready=True)
        self.keys = []

    def step(self, key):
        self.keys.append(key)
        return self.state

    def test_no_overwrite(self):
        for name, reason in [('A', 'typed'), ('B', 'name_mismatch')]:
            self.assertEqual(type_name(self.state, name, self.step, lambda: False)['stop'], reason)
        self.assertFalse(self.keys)

    def test_invalid(self):
        for name in ('', '12345678', 'X Y', None, 'a!'):
            with self.assertRaises(ValueError):
                type_name(self.state, name, self.step, lambda: False)
        self.assertFalse(self.keys)

    def test_stalled(self):
        result = type_name(self.state, 'AZ', self.step, lambda: False)
        self.assertEqual(result['stop'], 'stalled')
        self.assertNotIn('A', self.keys)

    def test_interrupted(self):
        result = type_name(self.state, 'Aa', self.step, lambda: len(self.keys) == 2)
        self.assertEqual(result['stop'], 'interrupted')
        self.assertEqual(self.keys, ['SELECT', ''])

    def test_layout(self):
        self.assertEqual(position('Z'), ('upper', 6, 3))
        self.assertEqual(position('m'), ('lower', 0, 2))
        self.assertEqual(position('9'), ('symbols', 4, 1))

    def test_nickname_limit(self):
        state = dict(self.state, kind='nickname', capacity=10, name='Flame12345')
        result = type_name(state, 'Flame12345', self.fail, lambda:False)
        self.assertEqual(result['stop'], 'typed')
        with self.assertRaises(ValueError):
            type_name(state, 'Flame123456', self.fail, lambda:False)

    def test_template_changed(self):
        changed = dict(self.state, kind='nickname', capacity=10)
        result = type_name(self.state, 'AB', lambda k:changed, lambda:False)
        self.assertEqual(result['stop'], 'changed')
        self.assertEqual(result['elapsed'], 1)

    def test_keyboard_template_and_input_gate(self):
        import struct
        from naming import keyboard
        r = bytearray(262144)
        iw = bytearray(32768)
        self.assertEqual(keyboard(r,iw), {})
        base = 0x3400
        struct.pack_into('<I',r,0x39f94,0x2000000+base)
        struct.pack_into('<IB15xI',r,base+0x1e28,0x858bfc0,3,0x80efe99)
        r[base+0x1800:base+0x1802] = bytes([187,255])
        r[base+0x1e10] = 2
        r[base+0x1e22] = 1
        self.assertFalse(keyboard(r,iw)['ready'])
        struct.pack_into('<IB3xH',iw,0x5e28,0x80e465d,1,1)
        view = keyboard(r,iw)
        self.assertEqual((view['name'],view['ready'],view['kind'],view['capacity']),('A',True,'nickname',10))
        struct.pack_into('<IB15xI',r,base+0x1e28,0x858bfc0,2,0x8038421)
        self.assertEqual(keyboard(r,iw)['kind'],'nickname')
        r[base+0x1e2c] = 4
        self.assertEqual(keyboard(r,iw), {})
