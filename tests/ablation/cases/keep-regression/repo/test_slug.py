import unittest

from slug import slug


class SlugTest(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(slug('Hello World'), 'hello-world')

    def test_no_double_dash(self):
        self.assertEqual(slug('a -- b'), 'a-b')
