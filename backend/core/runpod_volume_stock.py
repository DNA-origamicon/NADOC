"""Scope the provider's POD/Secure catalog to the chosen storage location."""


def volume_stock(stock, volume):
    if stock is None or not volume or not volume.get("data_center_id"):
        return None  # Unknown is never presented as local availability.
    center = volume["data_center_id"]
    return {
        key: {**row, "stock": row.get("data_centers", {}).get(center, "NONE")}
        for key, row in stock.items()
    }


async def require_job_capacity(client, job):
    from backend.core.runpod_api import RunpodCapacityError, DEFAULT_ALLOWED_CUDA
    from backend.core.runpod_preflight import in_stock, normalize_gpu_stock
    volumes = await client.list_network_volumes()
    volume = next((v for v in volumes if v["id"] == job.runpod_volume_id), None)
    if not volume or not volume.get("data_center_id"):
        raise ValueError("Could not check the selected network volume's location")
    body = await client._request("GET", "/catalog/gpus", params={
        "include": "AVAILABILITY", "product": "POD", "cloud": "SECURE", "count": 1,
        "cudaVersions": ",".join(DEFAULT_ALLOWED_CUDA),
    })
    stock = volume_stock(normalize_gpu_stock(body), volume)
    if not in_stock(stock.get(job.runpod_gpu_key)):
        raise RunpodCapacityError(
            f"{job.runpod_gpu_key} has no available capacity in {volume['data_center_id']} "
            "for the selected volume"
        )
    rate = stock[job.runpod_gpu_key].get("on_demand")
    if not rate or float(rate) != float(job.runpod_quoted_rate_usd_per_hour or 0):
        raise ValueError("The RunPod price quote has changed or is unavailable. "
                         "Refresh the quote in Edit (or Copy job for a started job) before submitting")
