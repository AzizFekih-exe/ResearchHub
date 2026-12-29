"""Known-item search proxy, using real catalog titles. No user interactions."""
import numpy as np
from corpus import load
from engine import Engine
from assistant_service import retrieve


def evaluate(engine, p, n=100):
    analyze = engine.v.build_analyzer()
    results = []
    for i in np.random.default_rng(42).permutation(len(p)):
        words = list(dict.fromkeys(w for w in analyze(p.iloc[i]["raw.title"]) if w in engine.v.vocabulary_))
        if len(words) < 4:
            continue
        q = "Find research papers about " + " ".join(words[:3])
        scores = (engine.text @ engine.v.transform([q]).T).toarray().ravel()
        before = np.argsort(-scores, kind="stable")[:5]
        after = [s["paper_id"] for s in retrieve(engine, p, q)]
        results.append((i in before, i in after))
        if len(results) == n:
            break
    print("Known-item hits at 5, original vs revised:", np.sum(results,axis=0), "out of",len(results))


if __name__ == "__main__":
    papers, users = load()
    evaluate(Engine(papers, users), papers)
