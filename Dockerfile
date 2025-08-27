# -----------------------
# 1. Base image
# -----------------------
FROM python:3.11-slim

# -----------------------
# 2. Set environment variables
# -----------------------
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# -----------------------
# 3. Install system dependencies
# -----------------------
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       gcc \
       libffi-dev \
       curl \
       wget \
       ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# -----------------------
# 4. Create app directory
# -----------------------
WORKDIR /app

# -----------------------
# 5. Install Python dependencies
# -----------------------
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# -----------------------
# 6. Copy application code
# -----------------------
COPY . .

# -----------------------
# 7. Create data directory
# -----------------------
RUN mkdir -p /app/data /app/logs

# -----------------------
# 8. Set permissions
# -----------------------
RUN chmod +x ./docker-entrypoint.sh

# -----------------------
# 9. Health check
# -----------------------
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; requests.get('http://httpbin.org/get', timeout=5)" || exit 1

# -----------------------
# 10. Set entrypoint
# -----------------------
ENTRYPOINT ["./docker-entrypoint.sh"]

# -----------------------
# 11. Default command
# -----------------------
CMD ["crawl"]


