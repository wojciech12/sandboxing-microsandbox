# Claude Code, Python + uv and git on Ubuntu, for claude-sandbox --image.
FROM docker.io/library/ubuntu:24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl git \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /uvx /usr/local/bin/

ENV UV_PYTHON_INSTALL_DIR=/opt/python \
    UV_PYTHON_BIN_DIR=/usr/local/bin \
    # Keeps uv from replacing the host's .venv in a mounted project.
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    DISABLE_AUTOUPDATER=1 \
    PATH=/root/.local/bin:$PATH

RUN uv python install --default 3.13

# The installer writes a machine ID that every sandbox would otherwise share.
RUN curl -fsSL https://claude.ai/install.sh | bash && rm -f /root/.claude.json

# WORKDIR alone leaves the folder out of the saved image with Podman.
RUN mkdir /workspace
WORKDIR /workspace
