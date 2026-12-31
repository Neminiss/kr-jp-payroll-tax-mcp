# Images pinned by digest (checked 2027-01-01) for reproducible builds (audit P2-6).
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

COPY --from=ghcr.io/astral-sh/uv@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f /uv /uvx /bin/

WORKDIR /app

# Copy dependency files first for layer caching
COPY pyproject.toml uv.lock ./

# Install production dependencies only
RUN uv sync --frozen --no-dev --no-install-project

# Copy source code
COPY src/ ./src/

# Install the project itself
RUN uv sync --frozen --no-dev

# Run as non-root user
USER nobody

ENV HOST=0.0.0.0 PORT=8080
ENV PYTHONUNBUFFERED=1
ENV LOG_LEVEL=WARNING
ENV FASTMCP_CHECK_FOR_UPDATES=off
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
 CMD python -c "import os,urllib.request;urllib.request.urlopen('http://localhost:'+os.environ.get('PORT','8080')+'/health')" || exit 1

# Direct python call - no uv overhead at runtime
CMD [".venv/bin/python", "-m", "krjp_payroll_mcp.server"]
