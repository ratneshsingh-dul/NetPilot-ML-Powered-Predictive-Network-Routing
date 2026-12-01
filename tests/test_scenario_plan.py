import unittest

from tools.scenario_plan import generate_plan


class ScenarioPlanTests(unittest.TestCase):
    def test_seed_produces_reproducible_runs(self):
        self.assertEqual(generate_plan(42, 8), generate_plan(42, 8))
        self.assertNotEqual(generate_plan(42, 8), generate_plan(43, 8))

    def test_all_scenarios_and_unique_run_ids(self):
        runs = generate_plan(7, 8)["runs"]
        self.assertEqual(len({run["scenario"] for run in runs}), 4)
        self.assertEqual(len({run["run_id"] for run in runs}), 8)

    def test_nonpositive_count_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_plan(42, 0)


if __name__ == "__main__":
    unittest.main()
