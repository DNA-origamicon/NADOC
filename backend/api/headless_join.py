"""Mouse-free End to side actions through the same guarded UI routes.

Use inside the intended document context (including headless_build.scratch_session).
Selections and previews are read-only; apply records one native cluster-join feature.
"""

from backend.api import routes_cluster_join as routes
from backend.core.join_end_side import EndSideJoinRequest


class EndToSide:
    def __init__(self):
        self.catalog = routes.faces()
        self.reset()

    def refresh(self):
        self.catalog = routes.faces()
        return self.reset()

    def reset(self):
        self.values = dict(
            method="end_to_side",
            algorithm_version=6 if self.catalog.get("lattice_type") == "HONEYCOMB" else 5,
            intersection_angle_deg=90.,
            expected_design_id=self.catalog["design_id"],
            expected_revision=self.catalog["revision"],
            quarter_turns=0,
            corner_depth=1,
            attachment_bp=None,
        )
        self.checked = None
        return self

    def _change(self, **values):
        if any(
            k in values
            for k in (
                "fixed_cluster_id",
                "moving_cluster_id",
                "side_face",
                "end_face",
                "quarter_turns",
                "rotation_deg",
                "corner_depth",
                "intersection_angle_deg",
            )
        ):
            self.values.pop("arrangement_id", None)
        self.values.update(values)
        self.checked = None
        return self

    def _cluster(self, cluster_id):
        entry = next(
            (c for c in self.catalog["clusters"] if c["cluster_id"] == cluster_id), None
        )
        if not entry or not entry["eligible"]:
            raise ValueError(entry.get("reason") if entry else "Unknown cluster.")
        return entry

    def select_side_cluster(self, cluster_id):
        entry = self._cluster(cluster_id)
        for field in ("side_face", "moving_cluster_id", "end_face"):
            self.values.pop(field, None)
        return self._change(
            fixed_cluster_id=cluster_id, attachment_bp=entry["midpoint_bp"]
        )

    def select_side(self, face_id):
        if face_id not in {
            f["id"]
            for f in self._cluster(self.values["fixed_cluster_id"])["faces"]
            if f["kind"] == "side"
        }:
            raise ValueError("Choose a lateral face.")
        for field in ("moving_cluster_id", "end_face"):
            self.values.pop(field, None)
        return self._change(side_face=face_id)

    def select_end_cluster(self, cluster_id):
        self._cluster(cluster_id)
        if (
            "side_face" not in self.values
            or cluster_id == self.values["fixed_cluster_id"]
        ):
            raise ValueError("Choose a side face, then a different cluster.")
        self.values.pop("end_face", None)
        return self._change(moving_cluster_id=cluster_id)

    def select_end(self, face_id):
        if face_id not in {
            f["id"]
            for f in self._cluster(self.values["moving_cluster_id"])["faces"]
            if f["kind"] == "end"
        }:
            raise ValueError("Choose an end cap.")
        return self._change(end_face=face_id)

    def set_attachment_bp(self, bp):
        return self._change(attachment_bp=bp)

    def center(self):
        return self.set_attachment_bp(
            self._cluster(self.values["fixed_cluster_id"])["midpoint_bp"]
        )

    def rotate(self, quarter_turns):
        return self._change(quarter_turns=quarter_turns, rotation_deg=None)

    def set_rotation_deg(self, degrees):
        """Roll around the selected end: HC uses 30°, square uses 90° steps."""
        return self._change(rotation_deg=degrees, quarter_turns=0)

    def set_corner_depth(self, layers):
        return self._change(corner_depth=layers)

    def set_intersection_angle(self, degrees):
        return self._change(intersection_angle_deg=degrees)

    def set_seam_limit(self, nucleotides):
        return self._change(max_bridge_nt=nucleotides)

    def arrangements(self):
        return routes.arrangements(EndSideJoinRequest.model_validate(self.values))

    def select_arrangement(self, arrangement_id):
        report = self.arrangements()
        if not any(a["id"] == arrangement_id for a in report["arrangements"]):
            raise ValueError("Choose an available polarity-compatible arrangement.")
        return self._change(arrangement_id=arrangement_id)

    def placement(self):
        return routes.placement(EndSideJoinRequest.model_validate(self.values))

    def preview(self):
        self.checked = None
        if not self.values.get("arrangement_id"):
            catalog = self.arrangements()
            if catalog.get("arrangements"):
                self.values["arrangement_id"] = catalog["arrangements"][0]["id"]
        report = routes.preview(EndSideJoinRequest.model_validate(self.values))
        if report["valid"]:
            self.checked = report["preview_token"]
        return report

    def apply(self):
        if not self.checked:
            raise ValueError("Preview the current selections before Apply.")
        body = EndSideJoinRequest.model_validate(
            {**self.values, "preview_token": self.checked}
        )
        self.checked = None
        return routes.apply(body)
