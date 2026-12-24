import unittest

from shop import Shop


class Gateway:
    def charge(self, amount):
        self.charged = amount


class ShopTest(unittest.TestCase):
    def setUp(self):
        self.shop = Shop({1: {'owner': 'a', 'amount': 5, 'paid': False}}, {'x': 3})

    def test_get(self):
        self.assertEqual(self.shop.get_invoice('a', 1)['amount'], 5)

    def test_reserve(self):
        self.assertTrue(self.shop.reserve('x', 2))
        self.assertFalse(self.shop.reserve('x', 2))

    def test_pay(self):
        self.assertTrue(self.shop.pay(1, Gateway())['paid'])
