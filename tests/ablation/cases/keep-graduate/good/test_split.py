import unittest

from split import split_bill


class SplitTest(unittest.TestCase):
    def test_shares_add_up(self):
        self.assertEqual(split_bill(1000, 3), [334, 333, 333])
