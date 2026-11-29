"""Numerical equivalence experiment: omit coordinates the lookup overwrites.

This is not an authoring command. The background Corner worker now reuses this
qualified numeric adapter, followed by mandatory whole-model screening.
The native insert construction, atom identities, gamma transform and threading
are preserved; only disposable clearance and closure-sweep work is omitted.
"""
from unittest.mock import patch

from experiments.corner_lookup import Lookup


class FastLookup(Lookup):
    def place(self,design,model,links):
        from backend.core import atomistic,corner_seam_placement as placement
        with patch.object(atomistic,'_apply_reciprocal_phosphate_clearance',lambda *a,**k:None), \
                patch.object(placement,'_closure_components',lambda *a,**k:[]):
            return super().place(design,model,links)
