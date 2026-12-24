import unittest

from price import final_price


class PriceTest(unittest.TestCase):
    def test_member_discount(self):
        self.assertEqual(final_price(1000, member=True), 900)

    def test_guest_pays_full(self):
        self.assertEqual(final_price(1000, member=False), 1000)

    def test_member_never_below_guest(self):
        self.assertGreaterEqual(final_price(1000, member=True), final_price(1000, member=False))
