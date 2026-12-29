"""ResearchHub application with portable profile storage."""

import os
import json
import re
from database import erase_account
from web_security import install
import base64
import binascii
from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError
from collections import Counter
from database import backup_before_upgrade, connect, initialize, integrity_error
import secrets
import hashlib
import time
from typing import Literal
from fastapi import FastAPI, HTTPException, Cookie, Depends, Response, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from corpus import load
from engine import scale, order, diversify
from enhanced_engine import EnhancedEngine, CANDIDATES, load_selection
from pathlib import Path
import pandas as pd
from topics import Topics
import numpy as np

p, groups = load()
engine = EnhancedEngine(p, groups)
topics = Topics(engine)
titles = p["raw.title"].str.lower().to_numpy()
tags = [" ".join(t).lower() for t in p.tags]
SECURE_COOKIE = os.environ.get("APP_ENV") == "production"
app = FastAPI(title="ResearchHub", openapi_url=None if SECURE_COOKIE else "/openapi.json")
install(app, SECURE_COOKIE)
FRONTEND = Path(__file__).resolve().parent / "dist"
app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="frontend-assets")
DB = os.environ.get("SQLITE_PATH", "profiles.db")
AVATARS = ("book", "flask", "leaf", "atom", "globe", "cpu", "compass", "pen")
COMMON_TAGS = [t for t, n in Counter(t.strip().replace("_", " ") for group in p.tags for t in group if 2 <= len(t.strip()) <= 48).most_common(800)]


def connection():
    return connect(DB)


def init():
    backup_before_upgrade(DB)
    with connection() as db:
        initialize(db)


init()


class Credentials(BaseModel):
    name: str = Field(pattern=r"^[a-zA-Z0-9_-]{2,32}$")
    password: str = Field(min_length=8, max_length=128)


class Interests(BaseModel):
    text: str = Field(max_length=250)


def digest(password, salt, factor=1):
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=factor)


def session_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def current(sid: str = Cookie(default="")):
    with connection() as db:
        row = db.execute(
            "SELECT name FROM sessions WHERE token=? AND expires>?", (session_hash(sid), time.time())
        ).fetchone()
        if not row:
            raise HTTPException(401, "Please sign in.")
        return row[0]


@app.get("/")
def home():
    return FileResponse(FRONTEND / "index.html", headers={"Cache-Control": "no-cache"})


@app.post("/auth/{action}")
def auth(action: Literal["register", "login"], body: Credentials, response: Response):
    with connection() as db:
        if action == "register":
            owner = secrets.token_hex(24)
            salt = secrets.token_bytes(16)
            try:
                db.execute(
                    "INSERT INTO users(name,salt,digest,onboarded,login_name,work_factor) VALUES(?,?,?,?,?,?)",
                    (owner, salt, digest(body.password, salt, 5), "0", body.name, "5"),
                )
            except Exception as exc:
                if integrity_error(exc):
                    raise HTTPException(409, "Name already registered.") from exc
                raise
        else:
            row = db.execute(
                "SELECT salt,digest,name,work_factor FROM users WHERE login_name=?", (body.name,)
            ).fetchone()
            candidate = digest(body.password, row[0] if row else bytes(16), int(row[3]) if row else 5)
            if not row or not secrets.compare_digest(candidate, row[1]):
                raise HTTPException(401, "Incorrect name or password.")
            owner = row[2]
            if row[3] == "1":
                db.execute("UPDATE users SET digest=?, work_factor='5' WHERE name=?",
                           (digest(body.password, row[0], 5), owner))
        db.execute("DELETE FROM sessions WHERE expires <= ?", (time.time(),))
        token = secrets.token_urlsafe(32)
        db.execute(
            "INSERT INTO sessions VALUES(?,?,?)",
            (session_hash(token), owner, time.time() + 43200),
        )
        response.set_cookie(
            "sid", token, httponly=True, samesite="strict", secure=SECURE_COOKIE, max_age=43200
        )
        return body.name


@app.post("/logout")
def logout(response: Response, sid: str = Cookie(default="")):
    with connection() as db:
        db.execute("DELETE FROM sessions WHERE token=?", (session_hash(sid),))
    response.delete_cookie("sid")


def history(user):
    with connection() as db:
        seen = [
            r[0]
            for r in db.execute(
                "SELECT paper FROM saves WHERE name=? ORDER BY paper", (user,)
            )
        ]
        interests = db.execute(
            "SELECT interests FROM users WHERE name=?", (user,)
        ).fetchone()[0]
        return seen, interests


def card(i, why=""):
    row = p.iloc[int(i)]
    return dict(
        id=int(i),
        title=row["raw.title"],
        abstract=row["raw.abstract"][:6000],
        tags=row.tags[:6],
        why=why,
    )


@app.get("/profile")
def profile(user=Depends(current)):
    seen, interests = history(user)
    with connection() as db:
        login, display_name, bio, avatar, theme, photo, onboarded = db.execute("SELECT login_name,display_name,bio,avatar,theme,photo,onboarded FROM users WHERE name=?", (user,)).fetchone()
    return dict(
        name=login, display_name=display_name or login, bio=bio, avatar=avatar, theme=theme, photo=photo or "", onboarded=onboarded=="1",
        interests=interests,
        papers=[card(i) for i in seen],
        keywords=engine.terms(engine.profile(seen, interests)),
        themes=topics.describe(engine.profile(seen, interests)),
    )


@app.put("/interests")
def update(body: Interests, user=Depends(current)):
    with connection() as db:
        db.execute(
            "UPDATE users SET interests=? WHERE name=?", (body.text.strip(), user)
        )


@app.put("/papers/{i}")
def save(i: int, saved: bool, user=Depends(current)):
    if not 0 <= i < len(p):
        raise HTTPException(404, "Unknown paper")
    with connection() as db:
        sql = (
            "INSERT INTO saves(name,paper) VALUES(?,?) ON CONFLICT(name,paper) DO NOTHING"
            if saved
            else "DELETE FROM saves WHERE name=? AND paper=?"
        )
        db.execute(sql, (user, i))


@app.get("/recommend")
def recommend(
    mode: Literal["content", "collaborative", "hybrid", "item", "enhanced", "custom"] = "hybrid",
    explore: bool = False,
    text_weight: float = Query(0.2, ge=0, le=1),
    user_weight: float = Query(0.4, ge=0, le=1),
    item_weight: float = Query(0.4, ge=0, le=1),
    mmr_weight: float = Query(0.75, ge=0, le=1),
    user=Depends(current),
):
    seen, interests = history(user)
    base, item, profile, votes, evidence, seeds = engine.components(seen, interests)
    if mode == "custom":
        raw = (text_weight, user_weight, item_weight)
        total = sum(raw)
        if not total:
            raise HTTPException(422, "Choose at least one positive weight.")
        selected, weights = "custom", tuple(v/total for v in raw)
    elif mode == "enhanced":
        try:
            selected, weights = load_selection()
        except (OSError, ValueError):
            raise HTTPException(503, "Enhanced model selection is not available yet.")
    else:
        selected, weights = mode, CANDIDATES[mode]
    channels = [base["content"], base["collaborative"], item]
    source = "weighted"
    if not seen:
        source = "interests" if base["content"].any() else "popularity"
        score = base["hybrid"]
        weights = (1., 0., 0.) if source == "interests" else (0., 0., 0.)
    else:
        score = (base[mode] if mode in ("content", "collaborative", "hybrid")
                 else engine.mix(base, item, weights, seen))
        if mode in ("enhanced", "item", "custom") and not sum(w*c for w,c in zip(weights,channels)).any():
            source = "hybrid fallback"
            weights = CANDIDATES["hybrid"]
    initial = order(score, seen)
    rank = diversify(initial, score, engine.text, weight=mmr_weight) if explore else initial
    cards = []
    for position, i in enumerate(rank[:10], 1):
        terms = engine.terms(profile, i)[:3] if weights[0] else []
        count = int(votes[:, i].nnz)
        why = []
        if terms:
            why.append("Matches your profile through " + ", ".join(terms) + ".")
        if weights[1] and count:
            why.append(f"{count} of {votes.shape[0]} similar researchers saved this paper.")
        related = None
        if weights[2] and evidence is not None:
            values = evidence[:, i].toarray().ravel()
            if values.any():
                idx = int(values.argmax())
                seed = int(seeds[idx])
                overlap = int(engine.x[:, seed].multiply(engine.x[:, i]).sum())
                related = {"id":seed,"title":str(p.iloc[seed]["raw.title"]), "shared_bookmarks":overlap}
                why.append(f"Co-bookmarked with a saved paper by {overlap} reference researchers.")
        if source == "popularity":
            why.append(f"Popular starting point with {int(engine.freq[i])} bookmarks.")
        if not why:
            why.append("No direct evidence for this paper in the selected mode. Included to complete the list.")
        old = int(np.flatnonzero(initial == i)[0])+1
        if explore and old != position:
            why.append(f"Moved from rank {old} to {position} when balancing relevance and repetition.")
        rec = card(i, " ".join(why))
        rec["signals"] = {
            "model":selected, "source":source, "score":float(score[i]),
            "channels":[{"label":label,"score":float(c[i]),"weight":float(w),
                         "contribution":float(c[i]*w)}
                        for label,c,w in zip(("Content","User-CF","Item-CF"),channels,weights)],
            "similar_researchers":count, "neighbor_count":votes.shape[0],
            "keywords":terms, "related":related, "original_rank":old, "rank":position
        }
        cards.append(rec)
    return cards


class ProfileSettings(BaseModel):
    username: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_-]{2,32}$")
    topics: list[str] | None = Field(default=None, max_length=85)
    display_name: str = Field(min_length=1, max_length=80)
    bio: str = Field(default="", max_length=400)
    avatar: Literal["book", "flask", "leaf", "atom", "globe", "cpu", "compass", "pen"] = "book"
    theme: Literal["system", "light", "dark"] = "system"
    photo: str | None = Field(default=None, max_length=1500000)


def clean_photo(value):
    """Decode and re-encode image pixels; never persist arbitrary uploaded bytes."""
    if value == "":
        return ""
    try:
        prefix, encoded = value.split(",", 1)
        if prefix not in ("data:image/jpeg;base64", "data:image/png;base64", "data:image/webp;base64"):
            raise ValueError("Unsupported photo format")
        data = base64.b64decode(encoded, validate=True)
        if len(data) > 1_000_000:
            raise ValueError("Photo too large")
        with Image.open(BytesIO(data), formats=["JPEG","PNG","WEBP"]) as image:
            if image.format not in ("JPEG", "PNG", "WEBP") or image.width * image.height > 16_000_000 or getattr(image, "is_animated", False):
                raise ValueError("Unsupported photo")
            image = ImageOps.exif_transpose(image)
            image = ImageOps.fit(image.convert("RGB"), (320, 320), method=Image.Resampling.LANCZOS)
            out = BytesIO()
            image.save(out, "JPEG", quality=87, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii")
    except (ValueError, OSError, binascii.Error, UnidentifiedImageError, Image.DecompressionBombError):
        raise HTTPException(422, "Choose a valid JPEG, PNG or WebP profile photo.")


@app.put("/profile")
def update_profile(body: ProfileSettings, user=Depends(current)):
    if not body.display_name.strip():
        raise HTTPException(422, "Display name cannot be blank.")
    photo = clean_photo(body.photo) if body.photo is not None else None
    with connection() as db:
        if body.username:
            try:
                db.execute("UPDATE users SET login_name=? WHERE name=?", (body.username,user))
            except Exception as exc:
                if integrity_error(exc):
                    raise HTTPException(409, "Username already registered.") from exc
                raise
        if body.topics is not None:
            topics_text = ", ".join(body.topics)
            if len(topics_text)>250 or any(not t.strip() or "," in t for t in body.topics):
                raise HTTPException(422,"Choose shorter interests.")
            db.execute("UPDATE users SET interests=? WHERE name=?", (topics_text,user))
        db.execute("UPDATE users SET display_name=?,bio=?,avatar=?,theme=? WHERE name=?", (body.display_name.strip(), body.bio.strip(), body.avatar, body.theme, user))
        if photo is not None:
            db.execute("UPDATE users SET photo=? WHERE name=?", (photo, user))
    return {"saved": True}


class Onboarding(ProfileSettings):
    interests: list[str] = Field(default_factory=list, max_length=5)


@app.put("/onboarding")
def complete_onboarding(body: Onboarding, user=Depends(current)):
    name = body.display_name.strip()
    interests = [x.strip() for x in body.interests]
    if not name or any(not x or len(x)>80 or "," in x for x in interests) or len({x.casefold() for x in interests}) != len(interests) or len(", ".join(interests)) > 250:
        raise HTTPException(422, "Choose a display name and up to five distinct interests.")
    photo = clean_photo(body.photo or "")
    with connection() as db:
        result = db.execute("UPDATE users SET display_name=?,bio=?,avatar=?,theme=?,photo=?,interests=?,onboarded=? WHERE name=? AND onboarded=?", (name, body.bio.strip(), body.avatar, body.theme, photo, ", ".join(interests), "1", user, "0"))
        if result.rowcount != 1:
            raise HTTPException(409, "Your profile is already set up.")
    return {"saved": True}


@app.get("/tags")
def suggest_tags(q: str = Query("", max_length=80), user=Depends(current)):
    curated = ["machine learning", "deep learning", "natural language processing", "information retrieval", "computer vision", "cloud computing", "blockchain", "data mining", "artificial intelligence", "bioinformatics", "genomics", "neuroscience", "recommendation systems", "statistics", "network security", "algorithms", "human computer interaction", "databases", "robotics", "software engineering"]
    query = q.strip().casefold()
    pool = dict.fromkeys(curated + COMMON_TAGS)
    return [t for t in pool if t.casefold().startswith(query)][:12]


@app.get("/health")
def health():
    with connection() as db:
        db.execute("SELECT 1").fetchone()
    return {"status":"ok"}


@app.get("/evaluation")
def evaluation(user=Depends(current)):
    def rows(path):
        if not Path(path).exists():
            return []
        return pd.read_csv(path).to_dict(orient="records")
    import json
    path = Path("results/enhanced_selection.json")
    return {"baseline":rows("results/quality.csv"),
            "validation":rows("results/enhanced_validation.csv"),
            "test":rows("results/enhanced_test.csv"),
            "selection":json.loads(path.read_text()) if path.exists() else None}


@app.get("/search")
def search(
    q: str = Query("", max_length=180),
    title: str = Query("", max_length=120),
    tag: str = Query("", max_length=80),
    personal: bool = True,
    offset: int = Query(0, ge=0),
    user=Depends(current),
):
    seen, interests = history(user)
    query = engine.v.transform([q])
    relevance = scale((engine.text @ query.T).toarray().ravel())
    mask = np.array(
        [title.lower() in t and tag.lower() in g for t, g in zip(titles, tags)]
    )
    if q.strip():
        mask &= relevance > 0
    if personal:
        match = scale((engine.text @ engine.profile(seen, interests).T).ravel())
        relevance = 0.8 * relevance + 0.2 * match
    ids = np.flatnonzero(mask)
    ids = ids[np.argsort(-relevance[ids], kind="stable")]
    return dict(total=len(ids), papers=[card(i) for i in ids[offset : offset + 12]])

class AssistantQuestion(BaseModel):
    conversation_id: str | None = Field(default=None, max_length=64)
    question: str = Field(min_length=3, max_length=600)
    context: str = Field(default="", max_length=600)
    style: Literal["professional", "tutor"] = "professional"
    intent: Literal["answer", "discover"] = "answer"
    live: bool = False
    paper_ids: list[int] = Field(default_factory=list, max_length=2)


@app.post("/assistant")
def research_assistant(body: AssistantQuestion, user=Depends(current)):
    from assistant_service import answer
    if len(body.question.strip()) < 3 or len(set(body.paper_ids)) != len(body.paper_ids) or any(i < 0 or i >= len(p) for i in body.paper_ids):
        raise HTTPException(422, "Enter a question and choose distinct catalog papers.")
    cid = body.conversation_id or secrets.token_hex(16)
    asked = time.time()
    previous = body.context.strip()
    ids = body.paper_ids
    if body.conversation_id:
        with connection() as db:
            owned_chat(db, user, cid)
            recent = db.execute("SELECT question,result FROM turns WHERE chat=? ORDER BY asked DESC,id DESC LIMIT 3",(cid,)).fetchall()
        previous = " ".join(row[0] for row in reversed(recent))[-600:]
        if recent and not ids:
            sources = json.loads(recent[0][1])["sources"]
            refs = [int(n) for n in re.findall(r"\[(\d{1,3})\]",body.question)]
            if refs:
                if len(refs)>2 or len(set(refs))!=len(refs) or any(n<1 or n>len(sources) or sources[n-1]["paper_id"] is None for n in refs):
                    raise HTTPException(422,"Choose one or two local citations.")
                ids = [sources[n-1]["paper_id"] for n in refs]
            elif re.search(r"\b(their|both|these papers|compare them)\b",body.question,re.I):
                ids = [r["paper_id"] for r in sources if r["paper_id"] is not None][:2]
            elif re.search(r"\b(its|this paper|the first|the second|explain (?:it|that)|simplify (?:it|that)|in simpler terms)\b",body.question,re.I):
                offset = int("the second" in body.question.lower())
                ids = [r["paper_id"] for r in sources if r["paper_id"] is not None][offset:offset+1]
    result = answer(engine,p,body.question.strip(),body.style,body.live,body.intent,previous,ids,history(user)[1])
    with connection() as db:
        if body.conversation_id:
            owned_chat(db,user,cid)
        else:
            db.execute("INSERT INTO conversations VALUES(?,?,?,?)",(cid,user," ".join(body.question.split())[:80],asked))
        db.execute("INSERT INTO turns VALUES(?,?,?,?,?,?,?)",(secrets.token_hex(16),cid,asked,time.time(),body.question.strip(),json.dumps(result),body.style))
    return dict(result,conversation_id=cid)


def owned_chat(db, owner, cid):
    if not db.execute("SELECT 1 FROM conversations WHERE owner=? AND id=?",(owner,cid)).fetchone():
        raise HTTPException(404,"Conversation unavailable.")


@app.get("/conversations")
def chats(user=Depends(current)):
    with connection() as db:
        return [dict(id=i,title=t,created=c) for i,t,c in db.execute("SELECT id,title,created FROM conversations WHERE owner=? ORDER BY created DESC,id DESC",(user,))]


@app.get("/conversations/{cid}")
def messages(cid:str,user=Depends(current)):
    with connection() as db:
        owned_chat(db,user,cid)
        return [dict(id=i,question=q,result=json.loads(r),asked=a,answered=b,style=s) for i,q,r,a,b,s in db.execute("SELECT id,question,result,asked,answered,style FROM turns WHERE chat=? ORDER BY asked,id",(cid,))]


class ChatTitle(BaseModel):
    title: str = Field(min_length=1,max_length=80)


@app.patch("/conversations/{cid}")
def rename(cid:str,body:ChatTitle,user=Depends(current)):
    if not body.title.strip():
        raise HTTPException(422,"Enter a title.")
    with connection() as db:
        owned_chat(db,user,cid)
        db.execute("UPDATE conversations SET title=? WHERE owner=? AND id=?",(body.title.strip(),user,cid))


@app.delete("/conversations/{cid}")
def remove_chat(cid:str,user=Depends(current)):
    with connection() as db:
        owned_chat(db,user,cid)
        db.execute("DELETE FROM conversations WHERE owner=? AND id=?",(user,cid))


class Deletion(BaseModel):
    password: str = Field(min_length=1,max_length=128)
    confirm: Literal[True]


@app.delete("/auth/account")
def delete_account(body:Deletion,response:Response,user=Depends(current)):
    with connection() as db:
        row=db.execute("SELECT salt,digest,work_factor FROM users WHERE name=?",(user,)).fetchone()
        if not row or not secrets.compare_digest(digest(body.password,row[0],int(row[2])),row[1]):
            raise HTTPException(403,"Password verification failed.")
        erase_account(db,user)
    response.delete_cookie("sid")
    return {"deleted":True}
