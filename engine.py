"""Shared ranking code for online profiles and offline experiments."""

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from scipy.sparse import vstack
from corpus import matrix


def scale(a):
    return a / (a.max() or 1)


def order(scores, seen):
    valid = np.ones(len(scores), bool)
    valid[list(seen)] = False
    ids = np.flatnonzero(valid)
    return ids[np.argsort(-scores[ids], kind="stable")]


def diversify(ranking, scores, text, weight=0.75):
    pool = ranking[:50]
    similarities = (text[pool] @ text[pool].T).toarray()
    penalty = np.zeros(len(pool))
    chosen = []
    for _ in range(min(10, len(pool))):
        objective = weight * scores[pool] - (1 - weight) * penalty
        objective[chosen] = -np.inf
        index = int(objective.argmax())
        chosen.append(index)
        penalty = np.maximum(penalty, similarities[index])
    return np.r_[pool[chosen], np.delete(pool, chosen), ranking[len(pool) :]]


class Engine:
    def __init__(self, papers, groups):
        self.p = papers
        self.v = TfidfVectorizer(
            stop_words="english",
            min_df=2,
            max_df=0.6,
            sublinear_tf=True,
            dtype=np.float32,
            strip_accents="unicode",
        )
        self.text = self.v.fit_transform(
            papers["raw.title"] + " " + papers["raw.abstract"].str[:6000]
        )
        self.words = self.v.get_feature_names_out()
        self.x = matrix(groups, len(papers))
        self.people = normalize(self.x)
        self.freq = self.x.sum(axis=0).A1
        self.pop = scale(self.freq)

    def profile(self, seen, interests=""):
        parts = [self.v.transform([interests])]
        if len(seen):
            parts.append(normalize(self.text[list(seen)].sum(axis=0).A))
        return normalize(vstack(parts).sum(axis=0).A)

    def score(self, seen, interests="", exclude=None):
        profile = self.profile(seen, interests)
        content = scale((self.text @ profile.T).ravel())
        sim = (self.people @ normalize(matrix([seen], len(self.p))).T).toarray().ravel()
        if exclude is not None:
            sim[exclude] = 0
        neighbors = np.argsort(-sim, kind="stable")[:40]
        neighbors = neighbors[sim[neighbors] > 0]
        votes = self.x[neighbors]
        cf = scale(votes.T @ sim[neighbors])
        hybrid = 0.5 * content + 0.5 * cf
        if not len(seen):
            hybrid = content if content.any() else self.pop
        return dict(content=content, collaborative=cf, hybrid=hybrid), profile, votes

    def terms(self, profile, paper=None):
        weights = profile.ravel()
        if paper is not None:
            weights = self.text[paper].multiply(weights).toarray().ravel()
        ids = np.flatnonzero(weights)
        return self.words[ids[np.argsort(-weights[ids])[:6]]].tolist()

    def recommend(self, seen, interests="", mode="hybrid", explore=False, exclude=None):
        scores, profile, votes = self.score(seen, interests, exclude)
        cold = not len(seen)
        selected = scores["hybrid" if cold else mode]
        ranking = order(selected, seen)
        if explore:
            initial = ranking.copy()
            ranking = diversify(ranking, selected, self.text)
        output = []
        for i in ranking[:10]:
            why = []
            if cold or mode != "collaborative":
                terms = self.terms(profile, i)
                if terms:
                    why.append(
                        "Matches your profile through " + ", ".join(terms[:3]) + "."
                    )
            if not cold and mode != "content":
                count = votes[:, i].nnz
                if count:
                    why.append(
                        f"{count} of {votes.shape[0]} similar researchers saved this paper."
                    )
            if not why:
                if cold and not profile.any():
                    why.append(
                        f"Popular starting point with {int(self.freq[i])} bookmarks."
                    )
                else:
                    why.append(
                        "No direct content or neighbor evidence for this paper in the selected mode. Included to complete the list."
                    )
            if explore and len(output) and initial[len(output)] != i:
                old = int(np.flatnonzero(initial == i)[0]) + 1
                why.append(
                    f"Moved from rank {old} to {len(output) + 1} when balancing relevance and repetition."
                )
            output.append((int(i), " ".join(why)))
        return output, self.terms(profile)
