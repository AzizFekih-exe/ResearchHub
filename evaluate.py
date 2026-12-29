"""Fixed protocol. Run from the project root. No test-based tuning."""

from time import perf_counter
import numpy as np
import pandas as pd
from corpus import load
from engine import Engine, order, diversify


def split(groups, seed=20261223):
    rng = np.random.default_rng(seed)
    train, test = [], []
    for group in groups:
        ids = rng.permutation(group)
        n = max(1, len(ids) // 5)
        train.append(sorted(ids[n:]))
        test.append(set(ids[:n]))
    return train, test


def metrics(ranking, relevant, k=10):
    hits = np.array([i in relevant for i in ranking[:k]])
    discounts = 1 / np.log2(np.arange(2, k + 2))
    ideal = min(k, len(relevant))
    first = next((j for j, i in enumerate(ranking, 1) if i in relevant), None)
    return dict(
        precision=hits.sum() / k,
        recall=hits.sum() / len(relevant),
        ndcg=hits @ discounts / discounts[:ideal].sum(),
        ap=(hits * np.cumsum(hits) / np.arange(1, k + 1)).sum() / ideal,
        rr=1 / first if first else 0,
        rr10=1 / first if first and first <= k else 0,
    )


def run():
    p, groups = load()
    train, test = split(groups)
    model = Engine(p, train)
    print("Train and test counts", model.x.nnz, sum(map(len, test)), flush=True)
    surprise = -np.log2((model.freq + 1) / (len(train) + 2))
    records, covered = [], {}
    started = perf_counter()
    for u, seen in enumerate(train):
        scores, _, _ = model.score(seen, exclude=u)
        ranks = {name: order(s, seen) for name, s in scores.items()}
        ranks["diverse"] = diversify(ranks["hybrid"], scores["hybrid"], model.text)
        for name, rank in ranks.items():
            ids = rank[:10]
            assert len(set(ids)) == 10 and not set(ids).intersection(seen)
            covered.setdefault(name, set()).update(ids)
            vectors = model.text[ids]
            ild = 1 - (vectors @ vectors.T).toarray()[np.triu_indices(10, 1)].mean()
            records.append(
                dict(
                    user=u,
                    model=name,
                    history=len(seen),
                    ild=ild,
                    novelty=surprise[ids].mean(),
                    **metrics(rank, test[u]),
                )
            )
        if u % 500 == 0:
            print(u, round(perf_counter() - started, 1), flush=True)
    df = pd.DataFrame(records)
    df.to_csv("results/per_user.csv.gz", index=False)
    means = df.drop(columns=["user", "history"]).groupby("model").mean()
    means["coverage"] = [len(covered[m]) / len(p) for m in means.index]
    means.to_csv("results/quality.csv")
    print(means.to_string())


if __name__ == "__main__":
    run()
