# Optional container image for self-hosting (MCPize hosts the Python runtime directly and does
# not need this file). Streamable HTTP on $PORT (default 8080), endpoint /mcp, health /health.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    HOST=0.0.0.0 \
    PORT=8080

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src

EXPOSE 8080
CMD ["python", "-m", "krjp_payroll_mcp.server"]
