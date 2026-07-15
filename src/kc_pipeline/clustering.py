from __future__ import annotations

from typing import Any

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import normalize


def choose_k(matrix: np.ndarray, requested: int | None = None) -> int:
    n = len(matrix)
    if n < 2:
        return 1
    if requested is not None:
        return max(2, min(requested, n))
    if n == 2:
        return 2
    best_k, best_score = 2, float("-inf")
    for k in range(2, min(10, n - 1) + 1):
        labels = KMeans(n_clusters=k, random_state=42, n_init=20).fit_predict(matrix)
        score = silhouette_score(matrix, labels, metric="cosine")
        if score > best_score:
            best_k, best_score = k, score
    return best_k


def clustering_diagnostics(matrix: np.ndarray) -> list[dict[str, float | int | None]]:
    """Return WCSS/inertia and silhouette values used to inspect k."""
    n = len(matrix)
    rows: list[dict[str, float | int | None]] = []
    for k in range(1, min(10, n) + 1):
        labels = KMeans(n_clusters=k, random_state=42, n_init=20).fit_predict(matrix)
        inertia = float(KMeans(n_clusters=k, random_state=42, n_init=20).fit(matrix).inertia_)
        silhouette = None
        if 2 <= k < n:
            silhouette = float(silhouette_score(matrix, labels, metric="cosine"))
        rows.append({"k": k, "inertia": inertia, "silhouette": silhouette})
    return rows


def cluster_kcs(kcs: list[dict[str, Any]], vectors: list[list[float]], k: int | None = None) -> dict[str, Any]:
    if not kcs:
        return {"k": 0, "items": [], "hierarchical_linkage": []}
    matrix = normalize(np.asarray(vectors, dtype=float))
    selected_k = choose_k(matrix, k)
    if len(kcs) == 1:
        kmeans_labels = hierarchical_labels = np.array([0])
        linkage_matrix: list = []
    else:
        kmeans_labels = KMeans(n_clusters=selected_k, random_state=42, n_init=20).fit_predict(matrix)
        linked = linkage(matrix, method="ward")
        hierarchical_labels = fcluster(linked, t=selected_k, criterion="maxclust") - 1
        linkage_matrix = linked.tolist()
    return {
        "k": selected_k,
        "selection_method": "manual" if k is not None else "maximum_silhouette_score",
        "diagnostics": clustering_diagnostics(matrix),
        "items": [
            {"kc_id": kc["kc_id"], "title": kc["title"], "kmeans_cluster": int(km), "hierarchical_cluster": int(hc)}
            for kc, km, hc in zip(kcs, kmeans_labels, hierarchical_labels)
        ],
        "hierarchical_linkage": linkage_matrix,
    }
