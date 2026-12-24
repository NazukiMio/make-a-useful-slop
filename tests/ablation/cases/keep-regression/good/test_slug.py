import unittest

from slug import slug


class SlugTest(unittest.TestCase):
    def test_shape_holds_for_any_title(self):
        for title in ('Hello World', 'a -- b', 'Hello!', '!Hi', '!!!', ''):
            out = slug(title)
            self.assertTrue(out)
            self.assertEqual(out, out.strip('-'))
            self.assertNotIn('--', out)
