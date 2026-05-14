FROM python:3.12-slim AS base

WORKDIR /app

# Install dependencies first for layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source
COPY . .
RUN pip install --no-cache-dir -e .

# Non-root user for security
RUN useradd --create-home appuser
USER appuser

ENTRYPOINT ["cloud-cost-optimizer"]
CMD ["scan", "--help"]
