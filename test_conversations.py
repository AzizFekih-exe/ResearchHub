import os
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from fastapi.testclient import TestClient

if os.getenv("DATABASE_URL") or os.getenv("APP_ENV")=="production":
    raise RuntimeError("Use an isolated development environment")
import app


class ConversationTests(unittest.TestCase):
    def setUp(self):
        folder=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(app,"DB",str(Path(folder)/"disposable.db")))
        self.enterContext(patch.dict(os.environ,RAG_MODEL="",RAG_ENDPOINT=""))
        if os.getenv("RH_TEST_PG"):
            import psycopg
            schema="rhqa"+uuid4().hex
            url=os.environ["RH_TEST_PG"]
            with psycopg.connect(url) as db:
                db.execute("CREATE SCHEMA "+schema)
            self.enterContext(patch.dict(os.environ,DATABASE_URL=url,PGOPTIONS="-c search_path="+schema))
        app.init()
        self.a,self.b=TestClient(app.app),TestClient(app.app)
        self.password="temporary-test"
        for client,name in [(self.a,"first"),(self.b,"second")]:
            self.assertEqual(client.post("/auth/register",json=dict(name=name,password=self.password)).status_code,200)
        self.q="Find papers about collaborative filtering"
        self.first=self.a.post("/assistant",json=dict(question=self.q)).json()
        self.cid=self.first["conversation_id"]
        self.path="/conversations/"+self.cid

    def test_history(self):
        self.assertEqual(self.a.get("/conversations").json()[0]["title"],self.q)
        self.assertEqual(self.a.patch(self.path,json={"title":"My notes"}).status_code,200)
        self.a.post("/logout")
        self.a.post("/auth/login",json=dict(name="first",password=self.password))
        stored=self.a.get(self.path).json()[0]
        self.assertEqual(stored["result"]["sources"],self.first["sources"])
        self.assertGreaterEqual(stored["answered"],stored["asked"])
        follow=self.a.post("/assistant",json=dict(question="Compare them",conversation_id=self.cid,style="tutor")).json()
        self.assertEqual([s["paper_id"] for s in follow["sources"]],[s["paper_id"] for s in self.first["sources"][:2]])
        self.assertEqual(self.a.get(self.path).json()[1]["style"],"tutor")
        self.assertEqual(self.a.delete(self.path).status_code,200)
        self.assertEqual(self.a.get(self.path).status_code,404)

    def test_isolation(self):
        self.assertEqual(self.b.get("/conversations").json(),[])
        self.assertEqual(self.b.get(self.path).status_code,404)
        self.assertEqual(self.b.delete(self.path).status_code,404)
        self.assertEqual(self.b.patch(self.path,json={"title":"Other"}).status_code,404)
        self.assertEqual(self.b.post("/assistant",json=dict(question="Compare them",conversation_id=self.cid)).status_code,404)

    def test_delete(self):
        path="/auth/account"
        data=dict(password=self.password,confirm=True)
        second_session=TestClient(app.app)
        second_session.post("/auth/login",json=dict(name="first",password=self.password))
        self.a.put("/papers/0?saved=true")
        self.assertEqual(TestClient(app.app).request("DELETE",path,json=data).status_code,401)
        self.assertEqual(self.a.request("DELETE",path,json=dict(data,confirm=False)).status_code,422)
        self.assertEqual(self.a.request("DELETE",path,json=dict(data,password="wrong")).status_code,403)
        self.assertEqual(self.a.request("DELETE",path,json=dict(data,owner="second")).status_code,200)
        self.assertEqual(second_session.get("/profile").status_code,401)
        self.assertEqual(self.b.get("/profile").status_code,200)
        with app.connection() as db:
            for table in ("turns","conversations","saves"):
                self.assertEqual(db.execute("SELECT count(*) FROM "+table).fetchone()[0],0)
            self.assertEqual(db.execute("SELECT count(*) FROM users").fetchone()[0],1)
            self.assertEqual(db.execute("SELECT count(*) FROM sessions").fetchone()[0],1)
