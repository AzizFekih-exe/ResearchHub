"""Paired, descriptive bootstrap on the held-out test users; not an external replication."""
import numpy as np
import pandas as pd
from enhanced_engine import load_selection

def run():
    data=pd.read_csv("results/enhanced_test_users.csv.gz")
    rng=np.random.default_rng(20261228)
    rows=[]
    for metric in ("precision","recall","ndcg"):
        wide=data.pivot(index="user",columns="model",values=metric)
        for challenger,reference in ((load_selection()[0],"collaborative"),("selected_mmr","hybrid_mmr"),("selected_mmr",load_selection()[0])):
            # Resampling the user index maintains pairing.
            delta=(wide[challenger]-wide[reference]).to_numpy()
            boot=np.array([delta[rng.integers(0,len(delta),len(delta))].mean() for _ in range(2000)])
            low,high=np.quantile(boot,[.025,.975])
            rows.append(dict(metric=metric,challenger=challenger,reference=reference,delta=delta.mean(),ci_low=low,ci_high=high))
    out=pd.DataFrame(rows)
    out.to_csv("results/enhanced_paired.csv",index=False)
    print(out.to_string(index=False))

if __name__=="__main__":
    run()
