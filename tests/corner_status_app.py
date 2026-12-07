"""Real application with an isolated detached-service client for UI checks."""
import os
from pathlib import Path
from backend.api.main import app  # noqa: F401
from backend.core import cluster_ssh
from backend.core.alpine_worker import WorkerClient

cluster_ssh._MANAGER = WorkerClient(Path(os.environ['NADOC_T_JOIN_E2E_ROOT'])/'alpine-worker')
