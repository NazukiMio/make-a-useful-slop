import unittest

from roman import parse


class RomanTest(unittest.TestCase):
    def test_values(self):
        for text, value in {'I': 1, 'IV': 4, 'IX': 9, 'XLII': 42, 'MCMXCIV': 1994}.items():
            self.assertEqual(parse(text), value)

    def test_rejects(self):
        for text in ('', 'IIII', 'VX', 'ABC'):
            with self.assertRaises(ValueError):
                parse(text)
