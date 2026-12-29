"""Separate unseen-user experiment and paired uncertainty estimates."""

import numpy as np
import pandas as pd
from engine import Engine, order
from corpus import load
from evaluate import metrics, split


def cold():
    p, groups = load()
    train, test = split(groups)
    rng = np.random.default_rng(7)
    new = set(rng.choice(len(train), len(train) // 5, replace=False))
    engine = Engine(p, [h for i, h in enumerate(train) if i not in new])
    rows = []
    for u in sorted(new):
        seed = [rng.choice(train[u])]
        scores, _, _ = engine.score(seed)
        for name, values in [
            ("no_history", engine.pop),
            ("pop_excluding_seed", engine.pop),
            ("single_seed_content", scores["content"]),
            ("single_seed_hybrid", scores["hybrid"]),
        ]:
            rank = order(values, [] if name == "no_history" else seed)
            rows.append(dict(model=name, **metrics(rank, test[u])))
    df = pd.DataFrame(rows).groupby("model").mean()
    print("Unseen profiles", len(new), df.to_string())
    df.to_csv("results/cold.csv")


def paired():
    df = pd.read_csv("results/per_user.csv.gz")
    rng = np.random.default_rng(102)
    results = []
    for metric in ["ndcg", "recall", "ild", "novelty"]:
        pairs = df.pivot(index="user", columns="model", values=metric)
        diff = (pairs.diverse - pairs.hybrid).to_numpy()
        means = [rng.choice(diff, len(diff)).mean() for _ in range(2000)]
        lo, hi = np.quantile(means, [0.025, 0.975])
        results.append(dict(metric=metric, difference=diff.mean(), low=lo, high=hi))
    frame = pd.DataFrame(results)
    print(frame)
    frame.to_csv("results/paired.csv", index=False)


if __name__ == "__main__":
    paired()
    cold()
