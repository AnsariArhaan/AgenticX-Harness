import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "harness"))
import pricing


class PricingTests(unittest.TestCase):
    def test_known_paid_model(self):
        cost, label = pricing.compute("gpt-5.4-mini", 1000000, 1000000)
        self.assertAlmostEqual(cost, 0.75 + 4.5)
        self.assertIn("paid rates", label)

    def test_provider_prefix_and_dots(self):
        c1, _ = pricing.compute("anthropic/claude-sonnet-5.5", 1000000, 0)
        c2, _ = pricing.compute("claude-sonnet-5-5", 1000000, 0)
        self.assertAlmostEqual(c1, 2.0)
        self.assertAlmostEqual(c2, 2.0)

    def test_unknown_model_is_na_not_a_guess(self):
        cost, label = pricing.compute("some-new-model-x", 1000, 1000)
        self.assertIsNone(cost)
        self.assertIn("unknown", label)

    def test_free_tier_is_labelled_notional(self):
        cost, label = pricing.compute("nvidia/nemotron-3-ultra-550b-a55b", 65488, 6866)
        self.assertAlmostEqual(cost, 65488 * 0.25 / 1e6 + 6866 * 2.0 / 1e6)
        self.assertIn("notional", label)

    def test_free_suffix_unlisted_model_has_no_price(self):
        cost, label = pricing.compute("vendor/some-model:free", 1000, 1000)
        self.assertIsNone(cost)

    def test_local_model_is_zero(self):
        cost, label = pricing.compute("qwen3.5:4b", 28858, 1350)
        self.assertEqual(cost, 0.0)
        self.assertIn("local", label)

    def test_every_entry_has_source_and_date(self):
        for name, e in pricing.load().items():
            self.assertTrue(e["source"].startswith("http"), name)
            self.assertTrue(e["retrieved"], name)
            self.assertIn(e["billing"], ("paid", "free_tier_notional", "local"), name)


if __name__ == "__main__":
    unittest.main()
