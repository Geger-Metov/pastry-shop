FROM python:3.15-slim-bookworm

# Copy the uv binary from Astral's official distroless image
COPY --from=ghcr.io/astral-sh/uv:0.13.6 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PATH="/notifier/.venv/bin:$PATH"

WORKDIR /notifier/

COPY pyproject.toml uv.lock .python-version README.md ./
RUN uv sync --locked --no-dev --no-install-project

COPY alembic.ini ./
COPY migration ./migration
COPY src ./src
RUN uv sync --locked --no-dev

RUN useradd --create-home notifier
USER notifier

CMD ["python", "-m", "notifier"]
