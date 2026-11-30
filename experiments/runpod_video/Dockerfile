FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends libx11-6 libxi6 libxrender1 libxfixes3 libxxf86vm1 libgl1 libsm6 libice6 libgomp1 openssh-server && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/nadoc
RUN pip install --no-cache-dir fastapi==0.135.1 uvicorn==0.41.0 psutil==7.2.2
COPY scripts/setup_optix_renderer.py scripts/setup_optix_renderer.py
RUN python scripts/setup_optix_renderer.py
COPY backend/rendering/ backend/rendering/
COPY backend/api/routes_optix_export.py backend/api/routes_optix_export.py
COPY experiments/runpod_video/service.py experiments/runpod_video/service.py
# No design, account credentials, simulation jobs or workspace in this image.
# SSH setup is supplied by the managed pod launcher, not a baked private key.
ENV NVIDIA_VISIBLE_DEVICES=all NVIDIA_DRIVER_CAPABILITIES=compute,utility
CMD ["python", "-m", "uvicorn", "experiments.runpod_video.service:app", "--host", "127.0.0.1", "--port", "8010"]
