"""Tests for one-time onboarding, secure photo storage and v1.2 DB migration."""
import base64
import os
import sqlite3
import tempfile
import unittest
from io import BytesIO
from PIL import Image
from fastapi.testclient import TestClient
from contextlib import closing

if os.getenv("DATABASE_URL") or os.getenv("APP_ENV") == "production":
    raise RuntimeError("Use an isolated local SQLite database for tests.")
import app

def example_photo():
    buffer=BytesIO()
    Image.new("RGB",(640,480),(15,39,80)).save(buffer,"PNG")
    return "data:image/png;base64,"+base64.b64encode(buffer.getvalue()).decode()

class OnboardingTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        old=app.DB
        self.addCleanup(setattr,app,"DB",old)
        app.DB=folder.name+"/test.db"
        app.init()
        self.c=TestClient(app.app)
        self.assertEqual(self.c.post("/auth/register",json={"name":"aziz","password":"test-password-12"}).status_code,200)

    def test_onboarding_flow(self):
        c=self.c
        self.assertFalse(c.get("/profile").json()["onboarded"])
        body={"display_name":"Aziz Researcher","bio":"ML student","interests":["machine learning","cloud computing","genomics","statistics","blockchain"],"avatar":"atom","photo":example_photo(),"theme":"dark"}
        self.assertEqual(c.put("/onboarding",json={**body,"interests":body["interests"]+["sixth"]}).status_code,422)
        self.assertEqual(c.put("/onboarding",json={**body,"interests":["genomics","GENOMICS"]}).status_code,422)
        self.assertFalse(c.get("/profile").json()["onboarded"])
        self.assertEqual(c.put("/onboarding",json=body).status_code,200)
        data=c.get("/profile").json()
        self.assertTrue(data["onboarded"])
        self.assertEqual(data["display_name"],"Aziz Researcher")
        self.assertEqual(data["interests"],", ".join(body["interests"]))
        self.assertTrue(data["photo"].startswith("data:image/jpeg;base64,"))
        with Image.open(BytesIO(base64.b64decode(data["photo"].split(",",1)[1]))) as image:
            self.assertEqual(image.size,(320,320))
            self.assertEqual(image.format,"JPEG")
        self.assertEqual(c.put("/onboarding",json=body).status_code,409)
        self.assertEqual(c.put("/interests",json={"text":data["interests"]+", robotics"}).status_code,200)
        self.assertEqual(c.post("/logout").status_code,200)
        self.assertEqual(c.post("/auth/login",json={"name":"aziz","password":"test-password-12"}).status_code,200)
        self.assertTrue(c.get("/profile").json()["onboarded"])

    def test_photo_validation_and_persistence(self):
        c=self.c
        body={"display_name":"Aziz","avatar":"book","theme":"dark"}
        self.assertEqual(c.put("/profile",json={**body,"photo":"data:image/svg+xml;base64,PHN2Zz4="}).status_code,422)
        self.assertEqual(c.put("/profile",json={**body,"photo":"data:image/jpeg;base64,YmFk"}).status_code,422)
        self.assertEqual(c.put("/profile",json={**body,"photo":example_photo()}).status_code,200)
        stored=c.get("/profile").json()["photo"]
        self.assertEqual(c.put("/profile",json={**body,"theme":"light"}).status_code,200)
        self.assertEqual(c.get("/profile").json()["photo"],stored)
        stranger=TestClient(app.app)
        self.assertEqual(stranger.get("/profile").status_code,401)
        self.assertEqual(c.put("/profile",json={**body,"photo":""}).status_code,200)
        self.assertEqual(c.get("/profile").json()["photo"],"")
    
    def test_legacy_migration(self):
        old=app.DB
        app.DB=old+".legacy"
        self.addCleanup(setattr,app,"DB",old)
        with closing(sqlite3.connect(app.DB)) as db, db:
            db.execute("CREATE TABLE users(name TEXT PRIMARY KEY,salt BLOB,digest BLOB,interests TEXT,display_name TEXT,bio TEXT,avatar TEXT,theme TEXT)")
            salt=b"test-salt-abcdef"
            db.execute("INSERT INTO users VALUES(?,?,?,?,?,?,?,?)",("olduser",salt,app.digest("old-password-12",salt),"machine learning","Original","Bio","atom","dark"))
        app.init()
        c=TestClient(app.app)
        self.assertEqual(c.post("/auth/login",json={"name":"olduser","password":"old-password-12"}).status_code,200)
        profile=c.get("/profile").json()
        self.assertTrue(profile["onboarded"])
        self.assertEqual((profile["display_name"],profile["interests"],profile["photo"]),("Original","machine learning",""))
