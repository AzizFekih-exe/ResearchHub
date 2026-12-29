"""Regression tests for app additions; external services mocked."""
import os
import tempfile
import os
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
import numpy as np
if os.getenv("DATABASE_URL") or os.getenv("APP_ENV") == "production":
    raise RuntimeError("Run tests only against a disposable local SQLite database")
import app
from engine import order
from assistant_service import retrieve

class Version12(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        old = app.DB
        self.addCleanup(setattr, app, 'DB', old)
        app.DB = self.folder.name + "/test.db"
        app.init()
        self.client = TestClient(app.app)
        result = self.client.post("/auth/register",json={"name":"testuser","password":"password-12"})
        self.assertEqual(result.status_code,200)

    def test_profile_and_tags(self):
        c=self.client
        self.assertIn("machine learning",c.get("/tags?q=machine%20lea").json())
        self.assertEqual(c.put("/profile",json={"display_name":"Aziz","bio":"Research","avatar":"atom","theme":"dark"}).status_code,200)
        profile=c.get("/profile").json()
        self.assertEqual((profile["display_name"],profile["avatar"],profile["theme"]),("Aziz","atom","dark"))
        self.assertEqual(c.put("/interests",json={"text":"machine learning, genomics"}).status_code,200)
        self.assertEqual(c.get("/profile").json()["interests"],"machine learning, genomics")
        self.assertEqual(TestClient(app.app).get("/tags").status_code,401)

    def test_custom_rank(self):
        c=self.client
        for i in [0,1,2]: c.put(f"/papers/{i}?saved=true")
        base,item,*_=app.engine.components([0,1,2],"")
        for w in [(1,0,0),(.2,.4,.4),(0,0,1)]:
            url=f"/recommend?mode=custom&text_weight={w[0]}&user_weight={w[1]}&item_weight={w[2]}"
            result=c.get(url)
            self.assertEqual(result.status_code,200)
            cards=result.json()
            self.assertEqual([x["id"] for x in cards],order(app.engine.mix(base,item,w,[0,1,2]),[0,1,2])[:10].tolist())
            self.assertTrue(all(np.isclose(sum(ch["contribution"] for ch in x["signals"]["channels"]),x["signals"]["score"]) for x in cards))
        self.assertEqual(c.get("/recommend?mode=custom&text_weight=0&user_weight=0&item_weight=0").status_code,422)

    def test_paging(self):
        a=self.client.get("/search?offset=0").json()
        b=self.client.get("/search?offset=12").json()
        self.assertEqual(a["total"],b["total"])
        self.assertTrue(set(p["id"] for p in a["papers"]).isdisjoint(p["id"] for p in b["papers"]))

    def test_assistant(self):
        c=self.client
        with patch.dict(os.environ,{"RAG_API_KEY":"","RAG_ENDPOINT":"","RAG_MODEL":""}):
            r=c.post("/assistant",json={"question":"genomic protein interactions","style":"tutor"}).json()
            self.assertFalse(r["generated"])
            self.assertGreater(len(r["sources"]),0)
            self.assertTrue(all(s["origin"]=="CiteULike-a" for s in r["sources"]))
            with patch("assistant_service.live_retrieve",return_value=[{"title":"Example live article","abstract":"Example abstract","url":"https://doi.org/10.0/example","origin":"Crossref","paper_id":None}]):
                r=c.post("/assistant",json={"question":"genomic protein interactions","live":True}).json()
                self.assertTrue(any(s["origin"]=="Crossref" for s in r["sources"]))
        self.assertEqual(TestClient(app.app).post("/assistant",json={"question":"genomics"}).status_code,401)
