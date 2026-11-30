"""Reviewed numeric archives admitted for endpoint scoring, not geometry promotion."""

from pathlib import Path

from backend.library.corner_lookup_sources import load_catalog

ROOT = Path(__file__).resolve().parents[2]
HC_TABLE = ROOT / "workspace/Shared Designs/Corner Studies/HC Lookup/table-platform"


def score_source(design):
    if design.lattice_type.value != "HONEYCOMB":
        return Path(__file__).parent / "corner_tables/square-v1", "square"
    # The expanded archive includes the 6HB donors. Verify coordinates and every
    # construction journal before offering them as score matches. Historical
    # provider identity is preserved: fresh exact endpoint comparison is advice,
    # not a declaration that these fits pass current whole-model screening.
    catalog = load_catalog(HC_TABLE / "sources.json", root=ROOT)
    expected = HC_TABLE.resolve()
    if any(
        (ROOT / table.manifest.path).resolve().parent != expected
        for table in catalog.tables
    ):
        raise ValueError("Unexpected HC scoring table")
    return HC_TABLE, "HC 6HB + platform"
