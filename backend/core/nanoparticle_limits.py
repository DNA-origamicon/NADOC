"""Resource bounds for explicit gold corona authoring and attachment jobs.

10,000 handles covers the highest-density preset at 100 nm (3,142 strands),
with headroom for manual counts matching the existing public API.
The nucleotide bound leaves room for the origami background and restoration.
These bounds do not change coverage estimates or molecular placement.
"""
MAX_GOLD_HANDLES = 10_000
MAX_GOLD_BASES = 2_000_000
MAX_GOLD_REFERENCE_NODES = 2_000_000
MAX_GOLD_REFERENCE_BYTES = 64_000_000

GOLD_FITTING_KINDS = frozenset({
    "nanoparticle-attach-overhang", "nanoparticle-bound-move", "nanoparticle-connection-relax",
})
GOLD_JOB_INPUT_BYTES = 32_000_000
GOLD_JOB_OUTPUT_BYTES = 64_000_000


def is_gold_fitting_job(operation):
    request = operation.get("request", {})
    return request.get("operation") == "append" and request.get("kind") in GOLD_FITTING_KINDS
