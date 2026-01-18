# Bishop - Main Application Dockerfile
# Multi-stage build for optimized production image

# Build stage
FROM python:3.12-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install Beads CLI
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && npm install -g @beads/bd

# Copy and install Python dependencies
COPY pyproject.toml ./
RUN pip install --no-cache-dir build \
    && pip wheel --no-cache-dir --no-deps --wheel-dir /app/wheels -e .

# Production stage
FROM python:3.12-slim

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js and Beads
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && npm install -g @beads/bd \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -u 1000 bishop \
    && mkdir -p /app /workspace \
    && chown -R bishop:bishop /app /workspace

# Copy wheels and install
COPY --from=builder /app/wheels /app/wheels
RUN pip install --no-cache-dir /app/wheels/*.whl

# Copy application code
COPY --chown=bishop:bishop src/ ./src/
COPY --chown=bishop:bishop assets/ ./assets/

# Switch to non-root user
USER bishop

# Environment variables
ENV BISHOP_HOST=0.0.0.0
ENV BISHOP_PORT=8000
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run application
CMD ["python", "-m", "bishop"]
