import unittest

from swiftlabel import labels


class CheapestTest(unittest.TestCase):
    def test_picks_the_lowest_price(self):
        rates = [{"service_code": "EXPRESS", "amount": 2900}, {"service_code": "GROUND", "amount": 490}]
        self.assertEqual(labels.cheapest(rates)["service_code"], "GROUND")

    def test_ignores_services_we_do_not_use(self):
        rates = [{"service_code": "FREIGHT", "amount": 100}, {"service_code": "GROUND", "amount": 490}]
        self.assertEqual(labels.cheapest(rates)["amount"], 490)
