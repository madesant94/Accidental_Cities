import unittest
import wfc
from app import app

class TestWFC(unittest.TestCase):
    def test_solvers(self):
        weights = dict.fromkeys(wfc.tiles, 1.0)
        self.assertEqual(len(wfc.tiles), 13)
        grid = wfc.generate_city(5, weights, 42)
        self.assertTrue(wfc.validate_city(grid))
        self.assertEqual(grid, wfc.generate_city(5, weights, 42))
        trace = []
        grid, stats = wfc.generate_with_backtracking(5, weights, 42, trace=trace)
        self.assertTrue(wfc.validate_city(grid))
        self.assertEqual(stats["status"], "solved")
        self.assertEqual(len(trace), stats["choices"])
        seen = {0}
        for node in trace:
            self.assertIn(node["parent"], seen)
            seen.add(node["id"])
    def test_weighted_api(self):
        with app.test_client() as client:
            response = client.post("/api/generate", json={"size": 4, "seed": 42, "weights": {"grass": 3.8}})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["weights"]["grass"], 3.8)
            self.assertEqual(sum(response.json["composition"].values()), 16)
            self.assertEqual(response.json["frames"][-1]["grid"], response.json["grid"])
            self.assertEqual(client.post("/api/generate", json={"weights": {"grass": 0}}).status_code, 400)

    def test_api(self):
        with app.test_client() as client:
            for solver in ("basic", "restarts", "backtracking"):
                response = client.post("/api/generate", json={"size": 4, "seed": 42, "solver": solver})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json["stats"]["status"], "solved")
            self.assertEqual(client.post("/api/generate", json={"size": 100}).status_code, 400)

if __name__ == "__main__":
    unittest.main()
