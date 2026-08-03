# Sandbox image used by src/sdlc/sandbox/docker_sandbox.py (docs/SANDBOX.md).
#
# Ships pytest + bandit preinstalled since containers run with
# `--network=none`: there is no opportunity to `pip install` anything at
# execution time, so every tool a node might need must already be baked in.
#
# Build with:
#   docker build -t sdlc-sandbox-python:3.12 -f docker/sandbox.Dockerfile .
FROM python:3.12-slim

RUN pip install --no-cache-dir pytest>=8.0 bandit>=1.7

# Runs as the built-in unprivileged `nobody` user; docker_sandbox.py pins
# `user="nobody"` explicitly at container-start time regardless of this
# default, so it's set here only for anyone invoking the image directly.
USER nobody

WORKDIR /workspace
