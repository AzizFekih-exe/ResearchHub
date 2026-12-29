"""Sequential, warm, in-process engine benchmark including explanations."""

import platform
import time
import psutil
import numpy as np
import pandas as pd
from corpus import load
from engine import Engine
from evaluate import split


def measure(size, n, mode, diverse):
    subset = p.iloc[:n]
    histories = [[i for i in group if i < n] for group in train[:size]]
    model = Engine(subset, histories)
    users = [u for u, h in enumerate(histories) if h]
    sample = np.random.default_rng(42).choice(users, 105, replace=False)
    timings = []
    for u in sample:
        start = time.perf_counter()
        model.recommend(histories[u], mode=mode, explore=diverse, exclude=u)
        timings.append(time.perf_counter() - start)
    times = np.asarray(timings[5:])
    return dict(
        model="diverse" if diverse else mode,
        users=size,
        papers=n,
        median_ms=np.median(times) * 1000,
        p95_ms=np.percentile(times, 95) * 1000,
        requests_s=1 / times.mean(),
        process_rss_mib=psutil.Process().memory_info().rss / 2**20,
    )


if __name__ == "__main__":
    print(
        platform.platform(),
        platform.python_version(),
        platform.machine(),
        psutil.cpu_count(),
    )
    p, groups = load()
    train, _ = split(groups)
    rows = [
        measure(u, n, "hybrid", False)
        for u, n in [(1400, 4250), (2800, 8500), (5551, 16980)]
    ]
    for mode in ["content", "collaborative", "hybrid"]:
        rows.append(measure(5551, 16980, mode, mode == "hybrid"))
    df = pd.DataFrame(rows)
    print(df.to_string())
    df.to_csv("results/system.csv", index=False)
