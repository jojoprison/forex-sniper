FROM python:3.13

# Install uv (fast Python package manager)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

# Configure uv: use system Python, don't create venv inside container
ENV UV_SYSTEM_PYTHON=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /application

# Copy pyproject.toml and uv.lock first for better layer caching
COPY pyproject.toml uv.lock ./

# Install dependencies with uv (using BuildKit cache mount for speed)
ARG ENVIRONMENT=production
RUN --mount=type=cache,target=/root/.cache/uv \
    if [ "$ENVIRONMENT" = "local" ]; then \
      echo "[docker] ENVIRONMENT=local: Installing with dev dependencies" && \
      uv export --frozen --extra dev --no-hashes --no-emit-project -o requirements.txt && \
      uv pip install --system -r requirements.txt; \
    else \
      echo "[docker] ENVIRONMENT=$ENVIRONMENT: Installing production dependencies" && \
      uv export --frozen --no-dev --no-hashes --no-emit-project -o requirements.txt && \
      uv pip install --system -r requirements.txt; \
    fi

# Copy application code
COPY . .
