"""Frozen candidate family, separate train/validation/test per user.

The original Session 1 results remain separate. This is a new exploratory
protocol on the same dataset, not a pristine external replication.
"""
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from corpus import load
from engine import order, diversify
from enhanced_engine import CANDIDATES, NEW_CANDIDATES, EnhancedEngine
from evaluate import metrics


def split_three(groups, seed=20261228):
    rng = np.random.default_rng(seed)
    train, validation, test = [], [], []
    for group in groups:
        ids = rng.permutation(group)
        n = max(1, len(ids)//5)
        test.append(set(ids[:n]))
        validation.append(set(ids[n:2*n]))
        train.append(sorted(ids[2*n:]))
    return train, validation, test


def run_stage(papers, train, targets, names, rerank_selected=None):
    engine = EnhancedEngine(papers, train)
    result, coverage = [], {name:set() for name in names}
    if rerank_selected:
        coverage["selected_mmr"] = set()
        coverage["hybrid_mmr"] = set()
    start = perf_counter()
    novelty = -np.log2((engine.freq+1)/(len(train)+2))
    for u, seen in enumerate(train):
        # Target training bookmarks are fully observed. They are valid in item co-occurrence.
        # The user-based channel excludes the target's own row.
        base, item, _, _, _, _ = engine.components(seen, exclude=u)
        ranks = {}
        for name in names:
            score = base[name] if name in base else engine.mix(base, item, CANDIDATES[name], seen)
            ranks[name] = order(score, seen)
            if name == rerank_selected:
                ranks["selected_mmr"] = diversify(ranks[name], score, engine.text)
            if rerank_selected and name == "hybrid":
                ranks["hybrid_mmr"] = diversify(ranks[name], score, engine.text)
        for name, rank in ranks.items():
            ids = rank[:10]
            assert len(set(ids))==10 and not set(ids).intersection(seen)
            coverage[name].update(ids)
            vectors = engine.text[ids]
            ild = 1-(vectors@vectors.T).toarray()[np.triu_indices(10,1)].mean()
            result.append(dict(user=u,model=name,ild=ild,novelty=novelty[ids].mean(),**metrics(rank,targets[u])))
        if u%500==0:
            print(u,round(perf_counter()-start,1),flush=True)
    df=pd.DataFrame(result)
    means=df.drop(columns="user").groupby("model").mean()
    means["coverage"]=[len(coverage[name])/len(papers) for name in means.index]
    return df, means


def run():
    p,groups=load()
    train,val,test=split_three(groups)
    for a,b,c,g in zip(train,val,test,groups):
        assert set(a).isdisjoint(b|c) and b.isdisjoint(c) and set(a)|b|c==set(g)
    print("Split counts",sum(map(len,train)),sum(map(len,val)),sum(map(len,test)),flush=True)
    # Evaluate and choose only on validation. Tie-break by fixed candidate order.
    vd, vm=run_stage(p,train,val,list(CANDIDATES))
    vd.to_csv("results/enhanced_validation_users.csv.gz",index=False)
    vm.to_csv("results/enhanced_validation.csv")
    chosen=max(NEW_CANDIDATES,key=lambda key:vm.loc[key,"ndcg"])
    print("Validation",vm.to_string(), "\nSelected",chosen,flush=True)
    config={"selected":chosen,"weights":list(CANDIDATES[chosen]),"selection_metric":"NDCG@10",
            "seed":20261228,"train_bookmarks":sum(map(len,train)),"validation_bookmarks":sum(map(len,val)),
            "test_bookmarks":sum(map(len,test)),"users":len(groups),"candidate_weights":CANDIDATES}
    Path("results/enhanced_selection.json").write_text(json.dumps(config,indent=2))
    # Refit on train + validation. Compare the frozen selection and original baselines once on test.
    refit=[sorted(set(a)|b) for a,b in zip(train,val)]
    td,tm=run_stage(p,refit,test,["content","collaborative","hybrid",chosen],chosen)
    td.to_csv("results/enhanced_test_users.csv.gz",index=False)
    tm.to_csv("results/enhanced_test.csv")
    print("Test",tm.to_string(),flush=True)


if __name__=="__main__":
    run()
