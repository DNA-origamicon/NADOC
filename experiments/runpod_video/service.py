"""Graphics-only experiment service. Bind to loopback; access via SSH tunnel."""
from fastapi import FastAPI

from backend.api.routes_optix_export import router

app = FastAPI(title="NADOC disposable OptiX experiment")
app.include_router(router, prefix="/api")
