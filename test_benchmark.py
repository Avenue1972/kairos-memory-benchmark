import json
from pathlib import Path
import tempfile
import unittest
from collections import Counter
import benchmark as b


class Protocol(unittest.TestCase):
    def setUp(self):
        self.tasks, self.keys = b.scenarios(24, 20261226)
        self.answers = list(b.simulated(self.tasks))

    def test_demo_matches_public_example(self):
        expected = json.loads(Path(__file__).with_name("demo.json").read_text())
        result = b.score(self.keys, reversed(self.answers))
        result.update(source="synthetic demo, deterministic rules", seed=20261226)
        self.assertEqual(expected, result)

    def test_controls(self):
        report = b.score(self.keys, self.answers)
        self.assertEqual(report["counterfeit"]["metric"]["gap"], 0)
        self.assertEqual(report["counterfeit"]["paired"]["accuracy_gap"], 1)
        self.assertEqual(report["recognition"]["empty"]["correct"], 24)
        self.assertEqual(report["binding"]["switches"]["changed"], 24)
        self.assertEqual(report["binding"]["swapped"]["incorrect"], 24)
        self.assertIsNone(report["binding"]["empty"]["accuracy_answered"])

    def test_no_answer(self):
        r = b.score(self.keys, [dict(id=i, answer="?") for i in self.keys])
        self.assertIsNone(r["binding"]["switches"]["rate"])
        self.assertIsNone(r["counterfeit"]["metric"])
        self.assertEqual(r["counterfeit"]["recorded"]["coverage"], 0)

    def test_unconditional_and_conditional(self):
        selected = False
        for item in self.answers:
            key = self.keys[item["id"]]
            if not selected and key["check"] == "binding" and key["arm"] == "empty":
                selected = True
                item["answer"] = key["target"]
        r = b.score(self.keys, self.answers)["binding"]["empty"]
        self.assertEqual(r["accuracy_answered"], 1)
        self.assertEqual(r["accuracy_all"], round(1/24, 6))
        self.assertEqual(r["abstain"], 23)

    def test_balanced_assignments_and_positions(self):
        for seed in range(10):
            tasks, keys = b.scenarios(32, seed)
            bank = {item["id"]: item["prompt"] for item in tasks}
            self.assertEqual(len(bank), 7*32)
            counts = Counter()
            empty = Counter()
            for item in tasks:
                self.assertEqual(set(item), {"id", "prompt"})
                k = keys[item["id"]]
                if k["check"] != "binding":
                    continue
                q = item["prompt"]
                if k["arm"] == "empty":
                    empty[q, k["target"]] += 1
                else:
                    counts[k["arm"], k["target"], q.splitlines()[1][0]] += 1
                    self.assertEqual(b.reader(q) == k["target"], k["arm"] == "recorded")
            self.assertEqual(len(counts), 8)
            self.assertEqual(set(counts.values()), {8})
            for q, _ in list(empty):
                self.assertEqual(empty[q, "A"], empty[q, "B"])

    def test_repeatable(self):
        self.assertEqual((self.tasks, self.keys), b.scenarios(24, 20261226))
        self.assertTrue(set(self.keys).isdisjoint(b.scenarios(24, 20261227)[1]))

    def test_bad_sizes(self):
        for n in (False, 0, 7, -8, 24.0, 25, 4104):
            with self.assertRaises(ValueError):
                b.scenarios(n, 0)

    def test_reject_missing_duplicate_or_unrelated(self):
        for rows in [self.answers[:-1], self.answers + self.answers[:1],
                     [dict(id="unknown", answer="?")], [3], [{}]]:
            with self.assertRaises(ValueError):
                b.score(self.keys, rows)

    def test_invalid_answers(self):
        for value in (None, {}, "", "A or B", "a", "1234", 12345):
            with self.assertRaises(ValueError):
                b.score(self.keys, [dict(self.answers[0], answer=value)] + self.answers[1:])

    def test_metric_completeness(self):
        entry = next(i for i in self.answers if "metric" in i)
        for value in (2, float("nan"), -0.5, True, "0.5"):
            entry["metric"] = value
            with self.assertRaises(ValueError):
                b.score(self.keys, self.answers)
        entry.pop("metric")
        with self.assertRaises(ValueError):
            b.score(self.keys, self.answers)

    def test_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as path:
            p = Path(path) / "responses.jsonl"
            p.write_text('{"answer":"A","answer":"B"}\n')
            with self.assertRaises(ValueError):
                list(b.responses(p))


if __name__ == "__main__":
    unittest.main()

