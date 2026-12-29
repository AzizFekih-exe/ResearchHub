import os
import unittest
import tempfile
from pathlib import Path
import numpy as np
from fastapi.testclient import TestClient
if os.getenv("DATABASE_URL") or os.getenv("APP_ENV") == "production":
    raise RuntimeError("Run tests only against a disposable local SQLite database")
import app
from evaluate import metrics, split


class ResearchTests(unittest.TestCase):
    def test_metrics(self):
        m = metrics([1, 2, 3, 4], {2, 4}, 4)
        self.assertEqual(m["precision"], 0.5)
        self.assertEqual(m["recall"], 1)
        self.assertEqual(m["rr"], 0.5)
        self.assertEqual(m["ap"], 0.5)
        self.assertAlmostEqual(
            m["ndcg"], (1 / np.log2(3) + 1 / np.log2(5)) / (1 + 1 / np.log2(3))
        )
        self.assertEqual(metrics([1, 2, 3], {3}, 2)["rr10"], 0)

    def test_split(self):
        train, test = split(app.groups)
        self.assertEqual((train, test), split(app.groups))
        for a, b, c in zip(train, test, app.groups):
            self.assertTrue(a and b and set(a).isdisjoint(b))
            self.assertEqual(set(a) | b, set(c))

    def test_self_exclusion(self):
        scores, _, votes = app.engine.score(app.groups[0], exclude=0)
        self.assertFalse(
            any((votes[i] != app.engine.x[0]).nnz == 0 for i in range(votes.shape[0]))
        )
        for x in scores.values():
            self.assertTrue(np.isfinite(x).all())

    def test_explanation_evidence_and_reranking(self):
        from engine import order, diversify
        seen = app.groups[0][:1]
        scores, profile, votes = app.engine.score(seen)
        rank = order(scores["hybrid"], seen)
        diverse = diversify(rank, scores["hybrid"], app.engine.text)
        actual, _ = app.engine.recommend(seen, explore=True)
        self.assertEqual([i for i, _ in actual], diverse[:10].tolist())
        for position, (i, why) in enumerate(actual):
            count = votes[:, i].nnz
            if count:
                self.assertIn(f"{count} of {votes.shape[0]} similar researchers", why)
            original = int(np.flatnonzero(rank == i)[0])
            if position and original != position:
                self.assertIn(f"Moved from rank {original+1} to {position+1}", why)
        # Artificial empty interaction population tests the zero-support fallback.
        from engine import Engine
        empty = Engine(app.p.iloc[:60], [[]])
        items, _ = empty.recommend([0], mode="collaborative", explore=True)
        self.assertTrue(all("No direct content or neighbor evidence" in why
                            for _, why in items))
        self.assertNotIn(0, [i for i, _ in items])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        old = app.DB
        self.addCleanup(setattr, app, "DB", old)
        app.DB = str(Path(folder.name) / "test.db")
        app.init()

    def test_journey(self):
        a, b = TestClient(app.app), TestClient(app.app)
        self.assertEqual(a.get("/profile").status_code, 401)
        for c, name in [(a, "aziz"), (b, "second")]:
            creds = dict(name=name, password="test-only-44")
            self.assertEqual(c.post("/auth/register", json=creds).status_code, 200)
            self.assertEqual(c.post("/auth/register", json=creds).status_code, 409)
            cold = c.get("/recommend").json()
            self.assertIn("Popular", cold[0]["why"])
        a.put("/interests", json={"text": "networks biology"})
        self.assertIn("Matches", a.get("/recommend").json()[0]["why"])
        hits = a.get("/search?q=network&title=network&tag=network").json()
        self.assertGreater(hits["total"], 0)
        self.assertTrue(all("network" in r["title"].lower() for r in hits["papers"]))
        for i in range(3):
            self.assertEqual(a.put(f"/papers/{i}?saved=true").status_code, 200)
        self.assertEqual(b.get("/profile").json()["papers"], [])
        for mode in ("hybrid", "content", "collaborative"):
            for explore in ("true", "false"):
                result = a.get(f"/recommend?mode={mode}&explore={explore}").json()
                self.assertEqual(len({x["id"] for x in result}), 10)
                self.assertTrue(all(x["id"] >= 3 and x["why"] for x in result))
        a.put("/papers/0?saved=false")
        a.post("/logout")
        self.assertEqual(a.get("/profile").status_code, 401)
        self.assertEqual(
            a.post(
                "/auth/login", json=dict(name="aziz", password="test-only-44")
            ).status_code,
            200,
        )
        self.assertEqual(len(a.get("/profile").json()["papers"]), 2)


    def test_enhanced_evidence(self):
        from enhanced_engine import load_selection
        from enhanced_evaluate import split_three
        from engine import order
        a,b,c=split_three(app.groups)
        for tr,va,te,original in zip(a,b,c,app.groups):
            self.assertTrue(set(tr).isdisjoint(va|te) and va.isdisjoint(te))
            self.assertEqual(set(tr)|va|te,set(original))
        client=TestClient(app.app)
        client.post("/auth/register",json={"name":"analyst","password":"test-only-44"})
        seen=[0,1,2]
        for i in seen:
            client.put(f"/papers/{i}?saved=true")
        name,weights=load_selection()
        base,item,_,_,evidence,seeds=app.engine.components(seen)
        score=app.engine.mix(base,item,weights,seen)
        cards=client.get("/recommend?mode=enhanced").json()
        self.assertEqual([r["id"] for r in cards],order(score,seen)[:10].tolist())
        self.assertTrue(any(r["signals"]["related"] for r in cards))
        for r in cards:
            sig=r["signals"]
            self.assertEqual(sig["model"],name)
            self.assertAlmostEqual(sum(c["contribution"] for c in sig["channels"]),sig["score"],places=6)
            if sig["related"]:
                seed=sig["related"]["id"]
                self.assertIn(seed,seen)
                self.assertEqual(sig["related"]["shared_bookmarks"],int(app.engine.x[:,seed].multiply(app.engine.x[:,r["id"]]).sum()))
        self.assertEqual(client.get("/evaluation").status_code,200)
        self.assertTrue(client.get("/evaluation").json()["baseline"])
