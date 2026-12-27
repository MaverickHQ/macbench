"""Keep the offline context worksheet consistent with the pinned study."""
import unittest

from tools.context_guide import PAGE, forecasts, render


class ContextGuide(unittest.TestCase):
    def test_planner_is_current(self):
        page = PAGE.read_text(encoding="utf-8")
        self.assertEqual(render(page), page, "Refresh with python3 -B tools/context_guide.py")

    def test_illustration_and_limits(self):
        data = forecasts()
        self.assertIsNone(data["1048576"]["glm"])
        for model, margin in (("glm", -4.15), ("cascade", 3.31), ("glimmer", 3.46)):
            self.assertEqual(round(22.05 - data["32768"][model][3], 2), margin)
        for models in data.values():
            for row in models.values():
                if row is not None:
                    weight, kv, start, peak = row
                    self.assertGreaterEqual(start, weight + kv)
                    self.assertGreaterEqual(peak, start)
