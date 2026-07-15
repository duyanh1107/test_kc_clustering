import numpy as np

from kc_pipeline.clustering import cluster_kcs


def test_both_cluster_labels_are_emitted():
    kcs = [{"kc_id": f"kc_{i}", "title": f"KC {i}"} for i in range(4)]
    vectors = [[1, 0], [.9, .1], [0, 1], [.1, .9]]
    result = cluster_kcs(kcs, vectors, k=2)
    assert result["k"] == 2
    assert len(result["items"]) == 4
    assert all("kmeans_cluster" in item and "hierarchical_cluster" in item for item in result["items"])

