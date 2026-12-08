"""Native oxDNA allocations, deliberately independent of atomistic NAMD models."""

PLANNING_NOTE = (
    "oxDNA uses coarse-grained particles and implicit solvent. VRAM forecasts use "
    "the stated upstream CUDA reference; runtime and total cost remain uncalibrated. "
    "Allocation defaults are editable requests, not measured requirements."
)


def cluster_defaults(profile, partition_name=None, gres_type=None):
    partition = profile.partition(partition_name or profile.default_partition)
    if partition is None:
        raise ValueError(f"Unknown {profile.name} partition {partition_name!r}")
    resources = {
        "partition": partition.name, "qos": profile.default_qos,
        "walltime": "02:00:00", "cores": 4, "mem_gb": 16,
        "gpus": 1 if partition.kind == "gpu" else 0,
    }
    if resources["gpus"]:
        resource = partition.gpu_resource(gres_type)
        if gres_type and resource is None:
            raise ValueError(f"Unknown GPU resource {gres_type!r}")
        if resource and resource.gres_type:
            resources["gres"] = f"gpu:{resource.gres_type}:1"
    return resources
