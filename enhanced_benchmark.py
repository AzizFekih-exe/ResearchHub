"""Sequential in-process endpoint timing, with SQLite and evidence, without network."""
import tempfile
from pathlib import Path
from time import perf_counter
import platform
import pandas as pd
import numpy as np
import psutil
import os
if os.getenv("DATABASE_URL") or os.getenv("APP_ENV") == "production":
    raise RuntimeError("Benchmark requires disposable SQLite")
os.environ["SQLITE_PATH"] = ":memory:"
import app

def run():
    print(platform.platform(),platform.python_version(),psutil.cpu_count())
    sample=np.random.default_rng(42).choice(len(app.groups),105,replace=False)
    results=[]
    with tempfile.TemporaryDirectory() as directory:
        app.DB=str(Path(directory)/"bench.db")
        app.init()
        with app.connection() as db:
            for u in sample:
                user=str(u)
                db.execute("INSERT INTO users(name,salt,digest,login_name) VALUES(?,?,?,?)",(user,b"",b"",user))
                db.raw.executemany("INSERT INTO saves VALUES(?,?)",[(user,int(i)) for i in app.groups[u]])
        for mode,mmr in (("hybrid",False),("hybrid",True),("enhanced",False),("enhanced",True)):
            times=[]
            for u in sample:
                t=perf_counter()
                cards=app.recommend(mode,mmr,mmr_weight=0.75,user=str(u))
                assert len(cards)==10
                times.append(perf_counter()-t)
            times=np.asarray(times[5:])
            results.append(dict(mode=mode,mmr=mmr,median_ms=np.median(times)*1000,p95_ms=np.percentile(times,95)*1000,
              requests_per_second=1/times.mean(),process_rss_mib=psutil.Process().memory_info().rss/2**20))
    out=pd.DataFrame(results)
    print(out.to_string(index=False))
    out.to_csv("results/local_system.csv",index=False)

if __name__=="__main__":
    run()
