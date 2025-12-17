FROM python:3.13

WORKDIR /application

COPY requirements.txt requirements.txt
RUN pip install -r requirements.txt

# Install dev dependencies at build time if ENVIRONMENT is local (passed via build-arg)
ARG ENVIRONMENT=production
COPY requirements-dev.txt requirements-dev.txt
RUN if [ "$ENVIRONMENT" = "local" ] && [ -f requirements-dev.txt ]; then \
      echo "[docker] ENVIRONMENT=local detected at build. Installing dev dependencies" && \
      pip install -r requirements-dev.txt; \
    else \
      echo "[docker] ENVIRONMENT=$ENVIRONMENT. Skipping dev dependencies at build"; \
    fi

COPY . .
