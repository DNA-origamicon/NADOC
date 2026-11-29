"""Complete-link clusters: every member pair must satisfy the stated limits."""
import numpy as np
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import squareform


def bounded_clusters(distances, limit=1.):
    matrix = np.asarray(distances,dtype=float)
    if (matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]
            or np.isnan(matrix).any() or (matrix < 0).any()
            or not np.array_equal(matrix,matrix.T) or np.any(np.diag(matrix))
            or not np.isfinite(limit) or limit <= 0):
        raise ValueError('Clustering requires symmetric nonnegative distances and a positive finite limit.')
    if len(matrix) < 2:
        return [[0]] if len(matrix) else []
    finite = np.where(np.isinf(matrix), max(limit*2,float(matrix[np.isfinite(matrix)].max())+limit),matrix)
    labels = fcluster(linkage(squareform(finite),method='complete'),t=limit,criterion='distance')
    groups = [[int(i) for i in np.flatnonzero(labels == value)] for value in np.unique(labels)]
    groups.sort(key=lambda members:members[0])
    return groups
