"""Item-neighborhood evidence and a validation-selected hybrid; baseline preserved."""
import json
from pathlib import Path

import numpy as np

from engine import Engine, scale, order, diversify


# Fix the candidate family before running validation. Coefficients in (text,user,item) order.
CANDIDATES = {
    "content": (1.0, 0.0, 0.0),
    "collaborative": (0.0, 1.0, 0.0),
    "hybrid": (0.5, 0.5, 0.0),
    "item": (0.0, 0.0, 1.0),
    "dual_cf": (0.0, 0.5, 0.5),
    "balanced": (0.2, 0.4, 0.4),
    "user_heavy": (0.1, 0.7, 0.2),
    "item_heavy": (0.1, 0.2, 0.7),
    "text_item": (0.3, 0.0, 0.7),
}
# Only new approaches can become the requested enhanced option.
NEW_CANDIDATES = ["item", "dual_cf", "balanced", "user_heavy", "item_heavy", "text_item"]


class EnhancedEngine(Engine):
    def __init__(self, papers, groups):
        super().__init__(papers, groups)
        self.item_columns = self.x.tocsc()
        self.item_norm = np.sqrt(self.freq)
        self.inv_item_norm = np.divide(
            1, self.item_norm, out=np.zeros_like(self.item_norm), where=self.item_norm > 0
        )

    def item_scores(self, seen):
        """Item cosine times support shrinkage, summed across distinct bookmarked seeds."""
        seen = np.asarray(sorted(set(seen)), dtype=int)
        if seen.size == 0:
            return np.zeros(len(self.p), np.float32), None, seen
        co = (self.item_columns[:, seen].T @ self.x).tocsr().astype(np.float32)
        # Shrink incidental overlaps. A support of 1 receives 1/4 of raw cosine.
        co.data *= co.data / (co.data + 3.0)
        co = co.multiply(self.inv_item_norm[seen, None]).multiply(self.inv_item_norm).tocsr()
        return scale(co.sum(axis=0).A1), co, seen

    def components(self, seen, interests="", exclude=None):
        base, profile, votes = super().score(seen, interests, exclude)
        item, evidence, seeds = self.item_scores(seen)
        return base, item, profile, votes, evidence, seeds

    def mix(self, base, item, weights, seen):
        if not len(seen):
            return base["hybrid"]
        t, u, i = weights
        fused = t * base["content"] + u * base["collaborative"] + i * item
        # Explicit cold-overlap fallback for unsupported enhanced scores.
        return fused if fused.any() else base["hybrid"]

    def enhanced_rank(self, seen, interests, weights, explore=False):
        base, item, profile, votes, evidence, seeds = self.components(seen, interests)
        fused = self.mix(base, item, weights, seen)
        rank = order(fused, seen)
        initial = rank.copy()
        if explore:
            rank = diversify(rank, fused, self.text)
        return rank, initial, fused, base, item, profile, votes, evidence, seeds


def load_selection(path="results/enhanced_selection.json"):
    data = json.loads(Path(path).read_text())
    name = data["selected"]
    if name not in NEW_CANDIDATES or tuple(data["weights"]) != CANDIDATES[name]:
        raise ValueError("Unexpected enhanced model selection")
    return name, CANDIDATES[name]
