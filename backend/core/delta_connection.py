"""Connection-only Delta session, isolated from Alpine workers and job APIs."""
import asyncio

from backend.core.cluster_ssh import ClusterConnection, ConnState, _kbdint_answers

HOST = "login.delta.ncsa.illinois.edu"
# NCSA's published login-node fingerprints, verified 2026-12-04:
# https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/login.html
HOST_FINGERPRINTS = frozenset({
    "SHA256:u1Er7JjQeq/lEPnVfZrHxkLRVRhxCyG6XgVN9sZd7ps",
    "SHA256:mIv7OqNSuuWnu1tlY//wG4gWAn4z0mbE11KkBXDAY/g",
    "SHA256:CHs2pS8uq9VEMYfjpiEkQnP14EGy0yc2l3Z50mC3wVc",
})
class DeltaSession(ClusterConnection):
    async def connect(self, host, user, password, duo_method="push", **kwargs):
        if host != HOST:
            raise ValueError("Delta session requires the NCSA login host")
        async def connector(h, u, p, d):
            return await connect_delta(h, u, p, d, session=self)
        await super().connect(host, user, password, duo_method, connector=connector)


# The detached worker uses its own DeltaSession; the API only holds its client.
from backend.core.delta_worker import DeltaWorkerClient
manager = DeltaWorkerClient()
connection_lock = asyncio.Lock()


async def connect_delta(host, user, password, duo_method, *, session=None):
    import asyncssh

    class DeltaClient(asyncssh.SSHClient):
        def connection_lost(self, exc):
            if session is not None and session.state == ConnState.CONNECTED:
                session.state = ConnState.EXPIRED
                session.last_error = "Delta connection closed; reconnect with NCSA Duo"
                session.last_error_kind = "network"

        def validate_host_public_key(self, host, addr, port, key):
            return host == HOST and key.get_fingerprint() in HOST_FINGERPRINTS

        def kbdint_auth_requested(self):
            return ""

        def kbdint_challenge_received(self, name, instructions, lang, prompts):
            return _kbdint_answers(password, "1" if duo_method == "push" else duo_method, prompts)

    return await asyncssh.connect(
        host, username=user, password=password, client_factory=DeltaClient,
        known_hosts=b"", login_timeout=120,
        keepalive_interval=30, keepalive_count_max=3,
    )
