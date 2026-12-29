"""Descriptive topics for profile inspection, independent of ranking."""

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from threadpoolctl import threadpool_limits


class Topics:
    def __init__(self, engine):
        self.engine = engine
        self.svd = TruncatedSVD(n_components=32, random_state=42)
        with threadpool_limits(limits=1):
            self.latent = normalize(self.svd.fit_transform(engine.text))

    def describe(self, profile):
        if not profile.any():
            return []
        projection = normalize(self.svd.transform(profile))
        scores = (self.latent @ projection.T).ravel()
        near = np.argsort(-scores)[:30]
        centroid = self.engine.text[near].sum(axis=0).A
        return self.engine.terms(centroid)[:4]
