# Dev container for FastAPI + Strawberry GraphQL development
ARG VARIANT="3.11"
FROM mcr.microsoft.com/devcontainers/python:${VARIANT}

# Use /workspaces/fastapi_graphql as the default workdir (VS Code will mount repo here)
WORKDIR /workspaces/fastapi_graphql

# Upgrade pip to the latest version
RUN pip install --no-cache-dir --upgrade pip

# Install Ruff for linting/formatting
RUN pip install --no-cache-dir ruff
