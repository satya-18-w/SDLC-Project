"""Default sandbox images per language (docs/SANDBOX.md §5).

`PYTHON_IMAGE` is a vetted image with `pytest`/`bandit` preinstalled so
generated code can be executed/scanned without any network access inside the
container (`--network=none` forbids installing dependencies at run time). See
`docker/sandbox.Dockerfile` for the build definition; build it locally with:

    docker build -t sdlc-sandbox-python:3.12 -f docker/sandbox.Dockerfile .
"""
PYTHON_IMAGE = "sdlc-sandbox-python:3.12"

DEFAULT_IMAGES = {
    "python": PYTHON_IMAGE,
}
