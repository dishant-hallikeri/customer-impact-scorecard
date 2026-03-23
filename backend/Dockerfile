FROM python:3.13-slim

WORKDIR /app

# Install build tools needed for pandas/numpy compilation + curl for healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends gcc g++ curl && rm -rf /var/lib/apt/lists/*

# Install dependencies first (cache layer)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# No secrets baked in — injected at runtime
ENV SNOWFLAKE_ACCOUNT=""
ENV SNOWFLAKE_USER=""
ENV SNOWFLAKE_WAREHOUSE=""
ENV SNOWFLAKE_DATABASE=""
ENV SNOWFLAKE_ROLE=""
ENV SNOWFLAKE_PRIVATE_KEY_B64=""

EXPOSE 8001

HEALTHCHECK --interval=30s --timeout=5s --retries=3 --start-period=10s \
  CMD curl -f http://localhost:8001/api/health || exit 1

CMD ["gunicorn", "main:app", \
     "-k", "uvicorn.workers.UvicornWorker", \
     "-b", "0.0.0.0:8001", \
     "-w", "4", \
     "--timeout", "120", \
     "--access-logfile", "-"]
