# Connect by Snash - Multi-stage Docker Build
# Enterprise-grade AI Platform Container

# ===== BUILD STAGE =====
FROM python:3.11-slim as builder

# Set build arguments
ARG BUILD_DATE
ARG VERSION
ARG VCS_REF

# Add metadata
LABEL maintainer="Connect by Snash Team <team@connectbysnash.com>" \
      org.label-schema.build-date=$BUILD_DATE \
      org.label-schema.name="Connect by Snash" \
      org.label-schema.description="Enterprise AI Platform with Multi-Agent Orchestration" \
      org.label-schema.version=$VERSION \
      org.label-schema.vcs-ref=$VCS_REF \
      org.label-schema.vcs-url="https://github.com/connectbysnash/platform" \
      org.label-schema.schema-version="1.0"

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    POETRY_NO_INTERACTION=1 \
    POETRY_VENV_IN_PROJECT=1 \
    POETRY_CACHE_DIR=/tmp/poetry_cache

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    git \
    libpq-dev \
    libffi-dev \
    libssl-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

# Install Poetry
RUN pip install poetry==1.7.1

# Set work directory
WORKDIR /app

# Copy dependency files
COPY requirements.txt .

# Create virtual environment and install dependencies
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
RUN pip install --upgrade pip setuptools wheel
RUN pip install -r requirements.txt

# ===== PRODUCTION STAGE =====
FROM python:3.11-slim as production

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    FLASK_APP=backend/app.py \
    FLASK_ENV=production

# Install runtime dependencies
RUN apt-get update && apt-get install -y \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Create non-root user
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Set work directory
WORKDIR /app

# Copy virtual environment from builder stage
COPY --from=builder /opt/venv /opt/venv

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p logs uploads backups temp \
    && chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 5000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:5000/health || exit 1

# Default command
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "--worker-class", "gevent", "--worker-connections", "1000", "--timeout", "30", "--keep-alive", "2", "--max-requests", "1000", "--max-requests-jitter", "100", "--preload", "--access-logfile", "-", "--error-logfile", "-", "backend.app:app"]

# ===== DEVELOPMENT STAGE =====
FROM production as development

# Switch back to root for development tools
USER root

# Install development dependencies
RUN apt-get update && apt-get install -y \
    vim \
    htop \
    postgresql-client \
    redis-tools \
    && rm -rf /var/lib/apt/lists/*

# Install development Python packages
RUN pip install \
    flask-debugtoolbar \
    pytest-xdist \
    pytest-benchmark \
    ipdb \
    jupyter

# Set development environment
ENV FLASK_ENV=development \
    FLASK_DEBUG=1

# Switch back to appuser
USER appuser

# Development command with hot reload
CMD ["python", "backend/app.py", "--dev"]

# ===== TESTING STAGE =====
FROM development as testing

# Switch to root for test setup
USER root

# Install additional testing tools
RUN pip install \
    pytest-html \
    pytest-json-report \
    pytest-timeout \
    coverage[toml] \
    bandit \
    safety

# Copy test configuration
COPY tests/ tests/
COPY pytest.ini .
COPY .coveragerc .

# Set testing environment
ENV FLASK_ENV=testing \
    TESTING=1

# Switch back to appuser
USER appuser

# Test command
CMD ["pytest", "tests/", "-v", "--cov=backend", "--cov-report=html", "--cov-report=term-missing"]

# ===== WORKER STAGE =====
FROM production as worker

# Worker-specific environment variables
ENV CELERY_BROKER_URL=redis://redis:6379/0 \
    CELERY_RESULT_BACKEND=redis://redis:6379/0

# Worker command
CMD ["celery", "-A", "backend.app.celery", "worker", "--loglevel=info", "--concurrency=4"]

# ===== SCHEDULER STAGE =====
FROM production as scheduler

# Scheduler-specific environment variables
ENV CELERY_BROKER_URL=redis://redis:6379/0 \
    CELERY_RESULT_BACKEND=redis://redis:6379/0

# Scheduler command
CMD ["celery", "-A", "backend.app.celery", "beat", "--loglevel=info"]

# ===== MONITORING STAGE =====
FROM production as monitoring

# Install monitoring tools
USER root
RUN pip install \
    flower \
    prometheus-flask-exporter

USER appuser

# Monitoring command (Flower for Celery monitoring)
CMD ["celery", "-A", "backend.app.celery", "flower", "--port=5555"]

# ===== MIGRATION STAGE =====
FROM production as migration

# Migration command
CMD ["python", "backend/app.py", "--migrate"]

# ===== BACKUP STAGE =====
FROM production as backup

# Install backup tools
USER root
RUN apt-get update && apt-get install -y \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

USER appuser

# Backup command
CMD ["python", "backend/app.py", "--backup"]

# ===== BUILD INFORMATION =====
# Build with: docker build --target production -t connect-by-snash:latest .
# Development: docker build --target development -t connect-by-snash:dev .
# Testing: docker build --target testing -t connect-by-snash:test .
# Worker: docker build --target worker -t connect-by-snash:worker .
# Scheduler: docker build --target scheduler -t connect-by-snash:scheduler .
# Monitoring: docker build --target monitoring -t connect-by-snash:monitoring .
# Migration: docker build --target migration -t connect-by-snash:migration .
# Backup: docker build --target backup -t connect-by-snash:backup .

# ===== SECURITY NOTES =====
# 1. Non-root user for security
# 2. Minimal base image
# 3. Multi-stage build for smaller production image
# 4. Health checks included
# 5. Proper file permissions
# 6. No secrets in image
# 7. Regular security updates recommended

# ===== PERFORMANCE NOTES =====
# 1. Gunicorn with gevent workers for async support
# 2. Connection pooling configured
# 3. Proper worker scaling
# 4. Memory and CPU limits recommended in deployment
# 5. Use external load balancer for production

# ===== MONITORING NOTES =====
# 1. Health check endpoint available
# 2. Prometheus metrics exposed
# 3. Structured logging enabled
# 4. Application performance monitoring ready
# 5. Error tracking configured