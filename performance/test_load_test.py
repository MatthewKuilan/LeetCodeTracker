import unittest

from load_test import meets_thresholds, percentile


class LoadMetricsTests(unittest.TestCase):
    def test_nearest_rank_percentiles(self):
        self.assertIsNone(percentile([], 0.95))
        self.assertEqual(percentile([12], 0.95), 12)
        self.assertEqual(percentile(list(range(1, 101)), 0.95), 95)

    def test_regression_thresholds(self):
        self.assertTrue(meets_thresholds(100, 500, 0.0, 500, 0.01))
        self.assertFalse(meets_thresholds(100, 501, 0.0, 500, 0.01))
        self.assertFalse(meets_thresholds(100, 100, 0.01, 500, 0.01))
        self.assertFalse(meets_thresholds(0, None, 1.0, 500, 0.01))


if __name__ == "__main__":
    unittest.main()
