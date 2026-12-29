from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix


def rows(name, limit):
    result = []
    with open("data/" + name) as stream:
        for i, line in enumerate(stream):
            size, *ids = map(int, line.split())
            if size != len(ids) or any(x < 0 or x >= limit for x in ids):
                raise ValueError((name, i))
            result.append(sorted(set(ids)))
    return result


def load():
    papers = pd.read_csv("data/raw-data.csv", encoding="latin1").fillna("")
    papers.index = papers["doc.id"] - 1
    if papers.index.tolist() != list(range(len(papers))):
        raise ValueError("Unexpected paper indexing")
    tags = Path("data/tags.dat").read_text(encoding="latin1").strip().split("\n")
    item_tags = rows("item-tag.dat", len(tags))
    papers["tags"] = [[tags[t].strip() for t in group] for group in item_tags]
    return papers, rows("users.dat", len(papers))


def matrix(groups, n):
    offsets = np.cumsum([0] + list(map(len, groups)))
    ids = [j for group in groups for j in group]
    return csr_matrix(
        (np.ones(len(ids), dtype=np.float32), ids, offsets), shape=(len(groups), n)
    )


if __name__ == "__main__":
    p, users = load()
    x = matrix(users, len(p))
    print(
        "Users, papers, bookmarks, density", *x.shape, x.nnz, x.nnz / np.prod(x.shape)
    )
    print(
        "Papers per user",
        pd.Series(list(map(len, users))).describe(
            percentiles=[0.25, 0.5, 0.75, 0.95, 0.99]
        ),
    )
    print("Empty fields", p.drop(columns="tags").eq("").sum())
    print(
        "Repeated values after first",
        p.drop(columns="tags").apply(lambda s: s.duplicated().sum()),
    )
    print(
        "Repeated interactions",
        sum(int(line.split()[0]) for line in open("data/users.dat")) - x.nnz,
    )
    print("Papers without tags", sum(~p.tags.astype(bool)))
    print(
        "Most frequent tags by paper",
        Counter(t for group in p.tags for t in group).most_common(20),
    )
    print("Abstracts above 6000 chars", (p["raw.abstract"].str.len() > 6000).sum())
    print("Papers with no bookmarks", (x.sum(axis=0) == 0).sum())
