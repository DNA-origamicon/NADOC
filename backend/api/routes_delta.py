"""Delta connection and discovery for the shared cluster execution lifecycle."""
from typing import Literal

from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field, SecretStr

from backend.core import delta_connection as delta
from backend.core.cluster_ssh import ClusterSSHError


router = APIRouter(prefix="/delta")


class DeltaConnectRequest(BaseModel):
    cluster_name: Literal["delta"] = "delta"
    host: Literal[delta.HOST] = delta.HOST
    user: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.-]+$")
    password: SecretStr = Field(min_length=1)
    duo_method: str = Field(default="push", pattern=r"^(push|1|[0-9]{6})$")


@router.get("/profiles")
def profiles():
    return {"profiles": [{"name": "delta", "host": delta.HOST}]}


@router.get("/status")
def status():
    return {**delta.manager.status(), "cluster_name": "delta", "execution_enabled": True}


@router.post("/connect")
async def connect(req: DeltaConnectRequest, background_tasks: BackgroundTasks):
    async with delta.connection_lock:
        if delta.manager.is_connected():
            raise HTTPException(409, "Disconnect the existing Delta session first")
        try:
            await delta.manager.connect(
                delta.HOST, req.user, req.password.get_secret_value(), req.duo_method,
            )
        except ClusterSSHError as exc:
            raise HTTPException(502, str(exc)) from exc
    from backend.api.routes_cluster import _reconcile_after_connect
    background_tasks.add_task(_reconcile_after_connect, delta.manager)
    return status()


@router.post("/disconnect")
async def disconnect():
    async with delta.connection_lock:
        await delta.manager.disconnect()
    return status()


@router.get('/availability')
async def availability(force: bool = False):
    from backend.core.delta_discovery import availability as discover
    try:
        return await discover(delta.manager, force=force)
    except ClusterSSHError as exc:
        raise HTTPException(502 if delta.manager.is_connected() else 409, str(exc)) from exc


@router.get('/preflight')
async def preflight():
    from backend.core.delta_discovery import preflight as inspect
    try:
        return await inspect(delta.manager)
    except ClusterSSHError as exc:
        raise HTTPException(502 if delta.manager.is_connected() else 409, str(exc)) from exc
