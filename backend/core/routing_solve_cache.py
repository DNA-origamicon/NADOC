"""Reuse completed integer routing solves with identical numeric dependencies.

Only successful/infeasible results are retained. A wall-clock timeout is never
reused; changing any objective, bound, constraint, or solver option recomputes.
"""
from copy import deepcopy
import numpy as np

from backend.core.topology_check_cache import cached


def solve(executor, objective, *, integrality, bounds, constraints, options):
    def array(value):
        values = np.asarray(value)
        return values.dtype.str, values.shape, values.tobytes()
    matrix = constraints.A.tocsc()
    key = (executor, array(objective), array(integrality), array(bounds.lb), array(bounds.ub), array(bounds.keep_feasible),
           matrix.shape, array(matrix.data), array(matrix.indices), array(matrix.indptr),
           array(constraints.lb), array(constraints.ub), array(constraints.keep_feasible),
           tuple(sorted((k, v) for k, v in options.items() if k != 'time_limit')))

    class Unfinished(Exception):
        def __init__(self, result):
            self.result = result

    def build():
        result = executor(objective, integrality=integrality, bounds=bounds,
                          constraints=constraints, options=options)
        if getattr(result, 'status', None) not in (0, 2):
            raise Unfinished(result)
        return deepcopy(result)
    try:
        return deepcopy(cached('routing-solve', key, build))
    except Unfinished as error:
        return error.result
