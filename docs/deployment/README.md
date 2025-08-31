# Connect by Snash Deployment Guide

## Overview

This comprehensive deployment guide covers all aspects of deploying Connect by Snash in various environments, from development to enterprise production deployments. The platform supports multiple deployment strategies including Docker, Kubernetes, cloud-native, and hybrid deployments.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Quick Start](#quick-start)
3. [Docker Deployment](#docker-deployment)
4. [Kubernetes Deployment](#kubernetes-deployment)
5. [Cloud Deployments](#cloud-deployments)
6. [Production Deployment](#production-deployment)
7. [High Availability Setup](#high-availability-setup)
8. [Monitoring & Observability](#monitoring--observability)
9. [Security Configuration](#security-configuration)
10. [Backup & Recovery](#backup--recovery)
11. [Troubleshooting](#troubleshooting)

## Prerequisites

### System Requirements

#### Minimum Requirements (Development)

- **CPU**: 2 cores
- **RAM**: 4 GB
- **Storage**: 20 GB SSD
- **Network**: 100 Mbps
- **OS**: Linux (Ubuntu 20.04+), macOS (10.15+), Windows 10+

#### Recommended Requirements (Production)

- **CPU**: 8+ cores
- **RAM**: 16+ GB
- **Storage**: 100+ GB NVMe SSD
- **Network**: 1 Gbps
- **OS**: Linux (Ubuntu 22.04 LTS)

#### Enterprise Requirements

- **CPU**: 16+ cores per node
- **RAM**: 32+ GB per node
- **Storage**: 500+ GB NVMe SSD with backup
- **Network**: 10 Gbps with redundancy
- **Load Balancer**: Hardware or software load balancer
- **Database**: Dedicated database cluster

### Software Dependencies

#### Required

- **Python**: 3.11+
- **Node.js**: 18+
- **Docker**: 24.0+
- **Docker Compose**: 2.20+
- **Git**: 2.30+

#### Optional (for specific deployments)

- **Kubernetes**: 1.28+
- **Helm**: 3.12+
- **Terraform**: 1.5+
- **Ansible**: 2.15+

### Database Requirements

#### Supported Databases

- **PostgreSQL**: 14+ (Recommended)
- **MySQL**: 8.0+
- **MongoDB**: 6.0+
- **Redis**: 7.0+ (for caching and sessions)

#### Database Sizing

| Environment | PostgreSQL | Redis | Storage |
|-------------|------------|-------|----------|
| Development | 1 GB | 256 MB | 10 GB |
| Staging | 4 GB | 1 GB | 50 GB |
| Production | 16+ GB | 4+ GB | 200+ GB |
| Enterprise | 64+ GB | 16+ GB | 1+ TB |

## Quick Start

### Local Development Setup

```bash
# Clone repository
git clone https://github.com/snash-world/connect-by-snash.git
cd connect-by-snash

# Create environment file
cp .env.example .env

# Edit configuration
nano .env

# Start with Docker Compose
docker-compose up -d

# Wait for services to be ready
docker-compose logs -f

# Access the application
open http://localhost:8000
```

### Environment Configuration

```bash
# .env file
# Application
APP_NAME="Connect by Snash"
APP_ENV=development
APP_DEBUG=true
APP_URL=http://localhost:8000
APP_SECRET_KEY=your-secret-key-here

# Database
DATABASE_URL=postgresql://snash:password@localhost:5432/connect_by_snash
REDIS_URL=redis://localhost:6379/0

# Security
JWT_SECRET_KEY=your-jwt-secret-key
ENCRYPTION_KEY=your-encryption-key

# External Services
OPENAI_API_KEY=your-openai-api-key
ANTHROPIC_API_KEY=your-anthropic-api-key

# Monitoring
MONITORING_ENABLED=true
LOG_LEVEL=INFO
```

## Docker Deployment

### Single Container Deployment

#### Dockerfile

```dockerfile
# Multi-stage build for production
FROM node:18-alpine AS frontend-builder

WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --only=production

COPY frontend/ ./
RUN npm run build

# Python backend
FROM python:3.11-slim AS backend

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY backend/ ./backend/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist/

# Create non-root user
RUN useradd --create-home --shell /bin/bash snash
USER snash

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

#### Build and Run

```bash
# Build image
docker build -t connect-by-snash:latest .

# Run container
docker run -d \
  --name connect-by-snash \
  -p 8000:8000 \
  -e DATABASE_URL=postgresql://user:pass@host:5432/db \
  -e REDIS_URL=redis://host:6379/0 \
  --restart unless-stopped \
  connect-by-snash:latest
```

### Docker Compose Deployment

#### docker-compose.yml

```yaml
version: '3.8'

services:
  # Application
  app:
    build:
      context: .
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://snash:${POSTGRES_PASSWORD}@postgres:5432/connect_by_snash
      - REDIS_URL=redis://redis:6379/0
      - JWT_SECRET_KEY=${JWT_SECRET_KEY}
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    volumes:
      - app_data:/app/data
      - app_logs:/app/logs
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 60s

  # Database
  postgres:
    image: postgres:15-alpine
    environment:
      - POSTGRES_DB=connect_by_snash
      - POSTGRES_USER=snash
      - POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./scripts/init-db.sql:/docker-entrypoint-initdb.d/init-db.sql
    ports:
      - "5432:5432"
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U snash -d connect_by_snash"]
      interval: 10s
      timeout: 5s
      retries: 5

  # Cache
  redis:
    image: redis:7-alpine
    command: redis-server --appendonly yes --requirepass ${REDIS_PASSWORD}
    volumes:
      - redis_data:/data
    ports:
      - "6379:6379"
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "redis-cli", "--raw", "incr", "ping"]
      interval: 10s
      timeout: 3s
      retries: 5

  # Reverse Proxy
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf
      - ./nginx/ssl:/etc/nginx/ssl
      - nginx_logs:/var/log/nginx
    depends_on:
      - app
    restart: unless-stopped

  # Monitoring
  prometheus:
    image: prom/prometheus:latest
    ports:
      - "9090:9090"
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml
      - prometheus_data:/prometheus
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
      - '--storage.tsdb.path=/prometheus'
      - '--web.console.libraries=/etc/prometheus/console_libraries'
      - '--web.console.templates=/etc/prometheus/consoles'
    restart: unless-stopped

  grafana:
    image: grafana/grafana:latest
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=${GRAFANA_PASSWORD}
    volumes:
      - grafana_data:/var/lib/grafana
      - ./monitoring/grafana/dashboards:/etc/grafana/provisioning/dashboards
      - ./monitoring/grafana/datasources:/etc/grafana/provisioning/datasources
    restart: unless-stopped

volumes:
  postgres_data:
  redis_data:
  app_data:
  app_logs:
  nginx_logs:
  prometheus_data:
  grafana_data:

networks:
  default:
    driver: bridge
```

#### Production Docker Compose

```yaml
# docker-compose.prod.yml
version: '3.8'

services:
  app:
    image: connect-by-snash:${VERSION:-latest}
    deploy:
      replicas: 3
      resources:
        limits:
          cpus: '2.0'
          memory: 4G
        reservations:
          cpus: '1.0'
          memory: 2G
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
    environment:
      - APP_ENV=production
      - APP_DEBUG=false
      - LOG_LEVEL=WARNING
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 15s
      timeout: 5s
      retries: 3
      start_period: 30s

  postgres:
    image: postgres:15-alpine
    deploy:
      resources:
        limits:
          cpus: '2.0'
          memory: 8G
        reservations:
          cpus: '1.0'
          memory: 4G
    environment:
      - POSTGRES_DB=connect_by_snash
      - POSTGRES_USER=snash
      - POSTGRES_PASSWORD_FILE=/run/secrets/postgres_password
    secrets:
      - postgres_password
    volumes:
      - postgres_data:/var/lib/postgresql/data
    command: >
      postgres
      -c max_connections=200
      -c shared_buffers=256MB
      -c effective_cache_size=1GB
      -c maintenance_work_mem=64MB
      -c checkpoint_completion_target=0.9
      -c wal_buffers=16MB
      -c default_statistics_target=100

secrets:
  postgres_password:
    external: true
  jwt_secret:
    external: true
  encryption_key:
    external: true
```

## Kubernetes Deployment

### Namespace and ConfigMap

```yaml
# namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: connect-by-snash
  labels:
    name: connect-by-snash
    environment: production

---
# configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
  namespace: connect-by-snash
data:
  APP_NAME: "Connect by Snash"
  APP_ENV: "production"
  APP_DEBUG: "false"
  LOG_LEVEL: "INFO"
  MONITORING_ENABLED: "true"
  DATABASE_HOST: "postgres-service"
  DATABASE_PORT: "5432"
  DATABASE_NAME: "connect_by_snash"
  REDIS_HOST: "redis-service"
  REDIS_PORT: "6379"
```

### Secrets

```yaml
# secrets.yaml
apiVersion: v1
kind: Secret
metadata:
  name: app-secrets
  namespace: connect-by-snash
type: Opaque
data:
  # Base64 encoded values
  DATABASE_PASSWORD: <base64-encoded-password>
  JWT_SECRET_KEY: <base64-encoded-jwt-secret>
  ENCRYPTION_KEY: <base64-encoded-encryption-key>
  OPENAI_API_KEY: <base64-encoded-openai-key>
  REDIS_PASSWORD: <base64-encoded-redis-password>
```

### PostgreSQL Deployment

```yaml
# postgres-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: postgres
  namespace: connect-by-snash
spec:
  replicas: 1
  selector:
    matchLabels:
      app: postgres
  template:
    metadata:
      labels:
        app: postgres
    spec:
      containers:
      - name: postgres
        image: postgres:15-alpine
        ports:
        - containerPort: 5432
        env:
        - name: POSTGRES_DB
          valueFrom:
            configMapKeyRef:
              name: app-config
              key: DATABASE_NAME
        - name: POSTGRES_USER
          value: "snash"
        - name: POSTGRES_PASSWORD
          valueFrom:
            secretKeyRef:
              name: app-secrets
              key: DATABASE_PASSWORD
        volumeMounts:
        - name: postgres-storage
          mountPath: /var/lib/postgresql/data
        resources:
          requests:
            memory: "2Gi"
            cpu: "500m"
          limits:
            memory: "4Gi"
            cpu: "1000m"
        livenessProbe:
          exec:
            command:
            - pg_isready
            - -U
            - snash
            - -d
            - connect_by_snash
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          exec:
            command:
            - pg_isready
            - -U
            - snash
            - -d
            - connect_by_snash
          initialDelaySeconds: 5
          periodSeconds: 5
      volumes:
      - name: postgres-storage
        persistentVolumeClaim:
          claimName: postgres-pvc

---
apiVersion: v1
kind: Service
metadata:
  name: postgres-service
  namespace: connect-by-snash
spec:
  selector:
    app: postgres
  ports:
  - port: 5432
    targetPort: 5432
  type: ClusterIP

---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: postgres-pvc
  namespace: connect-by-snash
spec:
  accessModes:
  - ReadWriteOnce
  resources:
    requests:
      storage: 100Gi
  storageClassName: fast-ssd
```

### Redis Deployment

```yaml
# redis-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: redis
  namespace: connect-by-snash
spec:
  replicas: 1
  selector:
    matchLabels:
      app: redis
  template:
    metadata:
      labels:
        app: redis
    spec:
      containers:
      - name: redis
        image: redis:7-alpine
        ports:
        - containerPort: 6379
        command:
        - redis-server
        - --appendonly
        - "yes"
        - --requirepass
        - $(REDIS_PASSWORD)
        env:
        - name: REDIS_PASSWORD
          valueFrom:
            secretKeyRef:
              name: app-secrets
              key: REDIS_PASSWORD
        volumeMounts:
        - name: redis-storage
          mountPath: /data
        resources:
          requests:
            memory: "1Gi"
            cpu: "250m"
          limits:
            memory: "2Gi"
            cpu: "500m"
        livenessProbe:
          exec:
            command:
            - redis-cli
            - ping
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          exec:
            command:
            - redis-cli
            - ping
          initialDelaySeconds: 5
          periodSeconds: 5
      volumes:
      - name: redis-storage
        persistentVolumeClaim:
          claimName: redis-pvc

---
apiVersion: v1
kind: Service
metadata:
  name: redis-service
  namespace: connect-by-snash
spec:
  selector:
    app: redis
  ports:
  - port: 6379
    targetPort: 6379
  type: ClusterIP

---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: redis-pvc
  namespace: connect-by-snash
spec:
  accessModes:
  - ReadWriteOnce
  resources:
    requests:
      storage: 20Gi
  storageClassName: fast-ssd
```

### Application Deployment

```yaml
# app-deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: connect-by-snash
  namespace: connect-by-snash
  labels:
    app: connect-by-snash
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: connect-by-snash
  template:
    metadata:
      labels:
        app: connect-by-snash
    spec:
      containers:
      - name: app
        image: connect-by-snash:1.0.0
        ports:
        - containerPort: 8000
        env:
        - name: DATABASE_URL
          value: "postgresql://snash:$(DATABASE_PASSWORD)@$(DATABASE_HOST):$(DATABASE_PORT)/$(DATABASE_NAME)"
        - name: REDIS_URL
          value: "redis://:$(REDIS_PASSWORD)@$(REDIS_HOST):$(REDIS_PORT)/0"
        envFrom:
        - configMapRef:
            name: app-config
        - secretRef:
            name: app-secrets
        resources:
          requests:
            memory: "2Gi"
            cpu: "500m"
          limits:
            memory: "4Gi"
            cpu: "1000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 60
          periodSeconds: 30
          timeoutSeconds: 10
        readinessProbe:
          httpGet:
            path: /ready
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
          timeoutSeconds: 5
        volumeMounts:
        - name: app-data
          mountPath: /app/data
        - name: app-logs
          mountPath: /app/logs
      volumes:
      - name: app-data
        persistentVolumeClaim:
          claimName: app-data-pvc
      - name: app-logs
        emptyDir: {}
      imagePullSecrets:
      - name: registry-secret

---
apiVersion: v1
kind: Service
metadata:
  name: connect-by-snash-service
  namespace: connect-by-snash
spec:
  selector:
    app: connect-by-snash
  ports:
  - port: 80
    targetPort: 8000
    protocol: TCP
  type: ClusterIP

---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data-pvc
  namespace: connect-by-snash
spec:
  accessModes:
  - ReadWriteMany
  resources:
    requests:
      storage: 50Gi
  storageClassName: shared-storage
```

### Ingress Configuration

```yaml
# ingress.yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: connect-by-snash-ingress
  namespace: connect-by-snash
  annotations:
    kubernetes.io/ingress.class: nginx
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/force-ssl-redirect: "true"
    nginx.ingress.kubernetes.io/proxy-body-size: "100m"
    nginx.ingress.kubernetes.io/rate-limit: "100"
    nginx.ingress.kubernetes.io/rate-limit-window: "1m"
spec:
  tls:
  - hosts:
    - api.snash.world
    - app.snash.world
    secretName: snash-tls-secret
  rules:
  - host: api.snash.world
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: connect-by-snash-service
            port:
              number: 80
  - host: app.snash.world
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: connect-by-snash-service
            port:
              number: 80
```

### Horizontal Pod Autoscaler

```yaml
# hpa.yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: connect-by-snash-hpa
  namespace: connect-by-snash
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: connect-by-snash
  minReplicas: 3
  maxReplicas: 20
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
      - type: Percent
        value: 10
        periodSeconds: 60
    scaleUp:
      stabilizationWindowSeconds: 60
      policies:
      - type: Percent
        value: 50
        periodSeconds: 60
```

### Helm Chart

#### Chart.yaml

```yaml
apiVersion: v2
name: connect-by-snash
description: Enterprise AI-powered automation platform
type: application
version: 1.0.0
appVersion: "1.0.0"
home: https://snash.world
sources:
  - https://github.com/snash-world/connect-by-snash
maintainers:
  - name: Snash Team
    email: support@snash.world
keywords:
  - ai
  - automation
  - workflow
  - enterprise
dependencies:
  - name: postgresql
    version: 12.x.x
    repository: https://charts.bitnami.com/bitnami
    condition: postgresql.enabled
  - name: redis
    version: 17.x.x
    repository: https://charts.bitnami.com/bitnami
    condition: redis.enabled
```

#### values.yaml

```yaml
# Default values for connect-by-snash
replicaCount: 3

image:
  repository: connect-by-snash
  pullPolicy: IfNotPresent
  tag: "1.0.0"

imagePullSecrets: []
nameOverride: ""
fullnameOverride: ""

serviceAccount:
  create: true
  annotations: {}
  name: ""

podAnnotations: {}

podSecurityContext:
  fsGroup: 1000

securityContext:
  capabilities:
    drop:
    - ALL
  readOnlyRootFilesystem: true
  runAsNonRoot: true
  runAsUser: 1000

service:
  type: ClusterIP
  port: 80
  targetPort: 8000

ingress:
  enabled: true
  className: "nginx"
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
  hosts:
    - host: api.snash.world
      paths:
        - path: /
          pathType: Prefix
  tls:
    - secretName: snash-tls-secret
      hosts:
        - api.snash.world

resources:
  limits:
    cpu: 1000m
    memory: 4Gi
  requests:
    cpu: 500m
    memory: 2Gi

autoscaling:
  enabled: true
  minReplicas: 3
  maxReplicas: 20
  targetCPUUtilizationPercentage: 70
  targetMemoryUtilizationPercentage: 80

nodeSelector: {}

tolerations: []

affinity: {}

# Application configuration
config:
  app:
    name: "Connect by Snash"
    env: production
    debug: false
    logLevel: INFO
  
  database:
    host: ""
    port: 5432
    name: connect_by_snash
    user: snash
  
  redis:
    host: ""
    port: 6379
    database: 0

# External dependencies
postgresql:
  enabled: true
  auth:
    postgresPassword: ""
    username: snash
    password: ""
    database: connect_by_snash
  primary:
    persistence:
      enabled: true
      size: 100Gi
      storageClass: fast-ssd
    resources:
      requests:
        memory: 2Gi
        cpu: 500m
      limits:
        memory: 4Gi
        cpu: 1000m

redis:
  enabled: true
  auth:
    enabled: true
    password: ""
  master:
    persistence:
      enabled: true
      size: 20Gi
      storageClass: fast-ssd
    resources:
      requests:
        memory: 1Gi
        cpu: 250m
      limits:
        memory: 2Gi
        cpu: 500m

# Monitoring
monitoring:
  enabled: true
  prometheus:
    enabled: true
  grafana:
    enabled: true
    adminPassword: ""

# Persistence
persistence:
  enabled: true
  storageClass: shared-storage
  accessMode: ReadWriteMany
  size: 50Gi
```

#### Installation

```bash
# Add Helm repository
helm repo add snash https://charts.snash.world
helm repo update

# Install with custom values
helm install connect-by-snash snash/connect-by-snash \
  --namespace connect-by-snash \
  --create-namespace \
  --values values-production.yaml

# Upgrade
helm upgrade connect-by-snash snash/connect-by-snash \
  --namespace connect-by-snash \
  --values values-production.yaml

# Uninstall
helm uninstall connect-by-snash --namespace connect-by-snash
```

## Cloud Deployments

### AWS Deployment

#### EKS Cluster Setup

```bash
# Install eksctl
curl --silent --location "https://github.com/weaveworks/eksctl/releases/latest/download/eksctl_$(uname -s)_amd64.tar.gz" | tar xz -C /tmp
sudo mv /tmp/eksctl /usr/local/bin

# Create EKS cluster
eksctl create cluster \
  --name connect-by-snash \
  --version 1.28 \
  --region us-west-2 \
  --nodegroup-name standard-workers \
  --node-type m5.xlarge \
  --nodes 3 \
  --nodes-min 1 \
  --nodes-max 10 \
  --managed

# Install AWS Load Balancer Controller
kubectl apply -k "github.com/aws/eks-charts/stable/aws-load-balancer-controller//crds?ref=master"

helm repo add eks https://aws.github.io/eks-charts
helm install aws-load-balancer-controller eks/aws-load-balancer-controller \
  --set clusterName=connect-by-snash \
  --set serviceAccount.create=false \
  --set serviceAccount.name=aws-load-balancer-controller \
  -n kube-system
```

#### RDS Database

```bash
# Create RDS instance
aws rds create-db-instance \
  --db-instance-identifier connect-by-snash-db \
  --db-instance-class db.r5.xlarge \
  --engine postgres \
  --engine-version 15.4 \
  --master-username snash \
  --master-user-password ${DB_PASSWORD} \
  --allocated-storage 100 \
  --storage-type gp3 \
  --storage-encrypted \
  --vpc-security-group-ids sg-xxxxxxxxx \
  --db-subnet-group-name connect-by-snash-subnet-group \
  --backup-retention-period 7 \
  --multi-az \
  --deletion-protection
```

#### ElastiCache Redis

```bash
# Create ElastiCache Redis cluster
aws elasticache create-replication-group \
  --replication-group-id connect-by-snash-redis \
  --description "Connect by Snash Redis Cluster" \
  --node-type cache.r6g.large \
  --engine redis \
  --engine-version 7.0 \
  --num-cache-clusters 2 \
  --cache-parameter-group-name default.redis7 \
  --cache-subnet-group-name connect-by-snash-cache-subnet \
  --security-group-ids sg-xxxxxxxxx \
  --at-rest-encryption-enabled \
  --transit-encryption-enabled \
  --auth-token ${REDIS_AUTH_TOKEN}
```

### Azure Deployment

#### AKS Cluster Setup

```bash
# Create resource group
az group create --name connect-by-snash-rg --location eastus

# Create AKS cluster
az aks create \
  --resource-group connect-by-snash-rg \
  --name connect-by-snash-aks \
  --node-count 3 \
  --node-vm-size Standard_D4s_v3 \
  --enable-addons monitoring \
  --enable-managed-identity \
  --generate-ssh-keys

# Get credentials
az aks get-credentials --resource-group connect-by-snash-rg --name connect-by-snash-aks
```

#### Azure Database for PostgreSQL

```bash
# Create PostgreSQL server
az postgres flexible-server create \
  --resource-group connect-by-snash-rg \
  --name connect-by-snash-db \
  --location eastus \
  --admin-user snash \
  --admin-password ${DB_PASSWORD} \
  --sku-name Standard_D4s_v3 \
  --tier GeneralPurpose \
  --storage-size 128 \
  --version 15
```

### Google Cloud Deployment

#### GKE Cluster Setup

```bash
# Create GKE cluster
gcloud container clusters create connect-by-snash \
  --zone us-central1-a \
  --machine-type e2-standard-4 \
  --num-nodes 3 \
  --enable-autoscaling \
  --min-nodes 1 \
  --max-nodes 10 \
  --enable-autorepair \
  --enable-autoupgrade

# Get credentials
gcloud container clusters get-credentials connect-by-snash --zone us-central1-a
```

#### Cloud SQL PostgreSQL

```bash
# Create Cloud SQL instance
gcloud sql instances create connect-by-snash-db \
  --database-version POSTGRES_15 \
  --tier db-custom-4-16384 \
  --region us-central1 \
  --storage-type SSD \
  --storage-size 100GB \
  --storage-auto-increase \
  --backup-start-time 03:00 \
  --enable-bin-log \
  --maintenance-window-day SUN \
  --maintenance-window-hour 04
```

## Production Deployment

### Infrastructure as Code (Terraform)

#### main.tf

```hcl
terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.23"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.11"
    }
  }
  
  backend "s3" {
    bucket = "connect-by-snash-terraform-state"
    key    = "production/terraform.tfstate"
    region = "us-west-2"
  }
}

provider "aws" {
  region = var.aws_region
}

# VPC
module "vpc" {
  source = "terraform-aws-modules/vpc/aws"
  
  name = "connect-by-snash-vpc"
  cidr = "10.0.0.0/16"
  
  azs             = ["us-west-2a", "us-west-2b", "us-west-2c"]
  private_subnets = ["10.0.1.0/24", "10.0.2.0/24", "10.0.3.0/24"]
  public_subnets  = ["10.0.101.0/24", "10.0.102.0/24", "10.0.103.0/24"]
  
  enable_nat_gateway = true
  enable_vpn_gateway = true
  
  tags = {
    Environment = "production"
    Project     = "connect-by-snash"
  }
}

# EKS Cluster
module "eks" {
  source = "terraform-aws-modules/eks/aws"
  
  cluster_name    = "connect-by-snash"
  cluster_version = "1.28"
  
  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnets
  
  eks_managed_node_groups = {
    main = {
      desired_capacity = 3
      max_capacity     = 10
      min_capacity     = 1
      
      instance_types = ["m5.xlarge"]
      
      k8s_labels = {
        Environment = "production"
        NodeGroup   = "main"
      }
    }
  }
  
  tags = {
    Environment = "production"
    Project     = "connect-by-snash"
  }
}

# RDS Database
resource "aws_db_instance" "main" {
  identifier = "connect-by-snash-db"
  
  engine         = "postgres"
  engine_version = "15.4"
  instance_class = "db.r5.xlarge"
  
  allocated_storage     = 100
  max_allocated_storage = 1000
  storage_type          = "gp3"
  storage_encrypted     = true
  
  db_name  = "connect_by_snash"
  username = "snash"
  password = var.db_password
  
  vpc_security_group_ids = [aws_security_group.rds.id]
  db_subnet_group_name   = aws_db_subnet_group.main.name
  
  backup_retention_period = 7
  backup_window          = "03:00-04:00"
  maintenance_window     = "sun:04:00-sun:05:00"
  
  multi_az               = true
  publicly_accessible    = false
  deletion_protection    = true
  
  tags = {
    Environment = "production"
    Project     = "connect-by-snash"
  }
}

# ElastiCache Redis
resource "aws_elasticache_replication_group" "main" {
  replication_group_id       = "connect-by-snash-redis"
  description                = "Connect by Snash Redis Cluster"
  
  node_type          = "cache.r6g.large"
  port               = 6379
  parameter_group_name = "default.redis7"
  
  num_cache_clusters = 2
  
  subnet_group_name  = aws_elasticache_subnet_group.main.name
  security_group_ids = [aws_security_group.redis.id]
  
  at_rest_encryption_enabled = true
  transit_encryption_enabled = true
  auth_token                 = var.redis_auth_token
  
  tags = {
    Environment = "production"
    Project     = "connect-by-snash"
  }
}
```

### CI/CD Pipeline (GitHub Actions)

```yaml
# .github/workflows/deploy.yml
name: Deploy to Production

on:
  push:
    branches: [main]
    tags: ['v*']

env:
  REGISTRY: ghcr.io
  IMAGE_NAME: ${{ github.repository }}

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v4
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.11'
    
    - name: Install dependencies
      run: |
        python -m pip install --upgrade pip
        pip install -r requirements.txt
        pip install -r requirements-dev.txt
    
    - name: Run tests
      run: |
        pytest tests/ --cov=backend --cov-report=xml
    
    - name: Security scan
      run: |
        bandit -r backend/
        safety check
    
    - name: Upload coverage
      uses: codecov/codecov-action@v3
      with:
        file: ./coverage.xml

  build:
    needs: test
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
    
    steps:
    - uses: actions/checkout@v4
    
    - name: Set up Docker Buildx
      uses: docker/setup-buildx-action@v3
    
    - name: Log in to Container Registry
      uses: docker/login-action@v3
      with:
        registry: ${{ env.REGISTRY }}
        username: ${{ github.actor }}
        password: ${{ secrets.GITHUB_TOKEN }}
    
    - name: Extract metadata
      id: meta
      uses: docker/metadata-action@v5
      with:
        images: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}
        tags: |
          type=ref,event=branch
          type=ref,event=pr
          type=semver,pattern={{version}}
          type=semver,pattern={{major}}.{{minor}}
    
    - name: Build and push Docker image
      uses: docker/build-push-action@v5
      with:
        context: .
        platforms: linux/amd64,linux/arm64
        push: true
        tags: ${{ steps.meta.outputs.tags }}
        labels: ${{ steps.meta.outputs.labels }}
        cache-from: type=gha
        cache-to: type=gha,mode=max

  deploy:
    needs: build
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main' || startsWith(github.ref, 'refs/tags/v')
    
    steps:
    - uses: actions/checkout@v4
    
    - name: Configure AWS credentials
      uses: aws-actions/configure-aws-credentials@v4
      with:
        aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
        aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
        aws-region: us-west-2
    
    - name: Update kubeconfig
      run: |
        aws eks update-kubeconfig --name connect-by-snash --region us-west-2
    
    - name: Deploy to Kubernetes
      run: |
        helm upgrade --install connect-by-snash ./helm/connect-by-snash \
          --namespace connect-by-snash \
          --create-namespace \
          --values helm/connect-by-snash/values-production.yaml \
          --set image.tag=${{ github.sha }} \
          --wait --timeout=10m
    
    - name: Run smoke tests
      run: |
        kubectl wait --for=condition=ready pod -l app=connect-by-snash -n connect-by-snash --timeout=300s
        kubectl exec -n connect-by-snash deployment/connect-by-snash -- python -m pytest tests/smoke/
```

## High Availability Setup

### Multi-Region Deployment

```yaml
# multi-region-values.yaml
global:
  regions:
    - name: us-west-2
      primary: true
    - name: us-east-1
      primary: false
    - name: eu-west-1
      primary: false

replication:
  enabled: true
  strategy: active-passive
  
database:
  replication:
    enabled: true
    read_replicas: 2
    cross_region: true

redis:
  cluster:
    enabled: true
    nodes: 6
    replicas: 1

loadBalancer:
  global: true
  healthCheck:
    enabled: true
    path: /health
    interval: 30s
  
failover:
  enabled: true
  automatic: true
  rto: 300  # Recovery Time Objective (seconds)
  rpo: 60   # Recovery Point Objective (seconds)
```

### Database High Availability

```yaml
# database-ha.yaml
postgresql:
  architecture: replication
  replication:
    enabled: true
    user: replicator
    password: ${REPLICATION_PASSWORD}
    readReplicas: 2
    synchronousCommit: "on"
    numSynchronousReplicas: 1
  
  primary:
    persistence:
      enabled: true
      size: 500Gi
      storageClass: fast-ssd
    resources:
      requests:
        memory: 8Gi
        cpu: 2000m
      limits:
        memory: 16Gi
        cpu: 4000m
    
    configuration: |
      max_connections = 200
      shared_buffers = 2GB
      effective_cache_size = 6GB
      maintenance_work_mem = 512MB
      checkpoint_completion_target = 0.9
      wal_buffers = 16MB
      default_statistics_target = 100
      random_page_cost = 1.1
      effective_io_concurrency = 200
      work_mem = 10MB
      min_wal_size = 1GB
      max_wal_size = 4GB
  
  readReplicas:
    persistence:
      enabled: true
      size: 500Gi
      storageClass: fast-ssd
    resources:
      requests:
        memory: 4Gi
        cpu: 1000m
      limits:
        memory: 8Gi
        cpu: 2000m
```

## Monitoring & Observability

### Prometheus Configuration

```yaml
# prometheus-config.yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

rule_files:
  - "alert_rules.yml"

alerting:
  alertmanagers:
    - static_configs:
        - targets:
          - alertmanager:9093

scrape_configs:
  - job_name: 'connect-by-snash'
    static_configs:
      - targets: ['connect-by-snash-service:80']
    metrics_path: /metrics
    scrape_interval: 30s
  
  - job_name: 'postgres-exporter'
    static_configs:
      - targets: ['postgres-exporter:9187']
  
  - job_name: 'redis-exporter'
    static_configs:
      - targets: ['redis-exporter:9121']
  
  - job_name: 'kubernetes-pods'
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: true
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
        action: replace
        target_label: __metrics_path__
        regex: (.+)
```

### Alert Rules

```yaml
# alert_rules.yml
groups:
  - name: connect-by-snash
    rules:
      - alert: HighErrorRate
        expr: rate(http_requests_total{status=~"5.."}[5m]) > 0.1
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "High error rate detected"
          description: "Error rate is {{ $value }} errors per second"
      
      - alert: HighResponseTime
        expr: histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m])) > 2
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High response time detected"
          description: "95th percentile response time is {{ $value }} seconds"
      
      - alert: DatabaseConnectionsHigh
        expr: pg_stat_database_numbackends / pg_settings_max_connections > 0.8
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Database connections high"
          description: "Database connections are at {{ $value }}% of maximum"
      
      - alert: PodCrashLooping
        expr: rate(kube_pod_container_status_restarts_total[15m]) > 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Pod is crash looping"
          description: "Pod {{ $labels.pod }} in namespace {{ $labels.namespace }} is crash looping"
```

### Grafana Dashboards

```json
{
  "dashboard": {
    "title": "Connect by Snash - Application Metrics",
    "panels": [
      {
        "title": "Request Rate",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(http_requests_total[5m])",
            "legendFormat": "{{ method }} {{ status }}"
          }
        ]
      },
      {
        "title": "Response Time",
        "type": "graph",
        "targets": [
          {
            "expr": "histogram_quantile(0.50, rate(http_request_duration_seconds_bucket[5m]))",
            "legendFormat": "50th percentile"
          },
          {
            "expr": "histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))",
            "legendFormat": "95th percentile"
          }
        ]
      },
      {
        "title": "Active Agents",
        "type": "stat",
        "targets": [
          {
            "expr": "agents_active_total",
            "legendFormat": "Active Agents"
          }
        ]
      },
      {
        "title": "Workflow Executions",
        "type": "graph",
        "targets": [
          {
            "expr": "rate(workflow_executions_total[5m])",
            "legendFormat": "{{ status }}"
          }
        ]
      }
    ]
  }
}
```

## Security Configuration

### Network Policies

```yaml
# network-policies.yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: connect-by-snash-network-policy
  namespace: connect-by-snash
spec:
  podSelector:
    matchLabels:
      app: connect-by-snash
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          name: ingress-nginx
    - podSelector:
        matchLabels:
          app: prometheus
    ports:
    - protocol: TCP
      port: 8000
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: postgres
    ports:
    - protocol: TCP
      port: 5432
  - to:
    - podSelector:
        matchLabels:
          app: redis
    ports:
    - protocol: TCP
      port: 6379
  - to: []
    ports:
    - protocol: TCP
      port: 443
    - protocol: TCP
      port: 80
    - protocol: UDP
      port: 53
```

### Pod Security Standards

```yaml
# pod-security-policy.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: connect-by-snash
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted

---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: connect-by-snash
  namespace: connect-by-snash
automountServiceAccountToken: false

---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  namespace: connect-by-snash
  name: connect-by-snash-role
rules:
- apiGroups: [""]
  resources: ["configmaps", "secrets"]
  verbs: ["get", "list"]

---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: connect-by-snash-rolebinding
  namespace: connect-by-snash
subjects:
- kind: ServiceAccount
  name: connect-by-snash
  namespace: connect-by-snash
roleRef:
  kind: Role
  name: connect-by-snash-role
  apiGroup: rbac.authorization.k8s.io
```

## Backup & Recovery

### Database Backup

```bash
#!/bin/bash
# backup-database.sh

set -e

# Configuration
DB_HOST="${DB_HOST:-localhost}"
DB_PORT="${DB_PORT:-5432}"
DB_NAME="${DB_NAME:-connect_by_snash}"
DB_USER="${DB_USER:-snash}"
BACKUP_DIR="${BACKUP_DIR:-/backups}"
S3_BUCKET="${S3_BUCKET:-connect-by-snash-backups}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"

# Create backup directory
mkdir -p "$BACKUP_DIR"

# Generate backup filename
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="${BACKUP_DIR}/connect_by_snash_${TIMESTAMP}.sql.gz"

echo "Starting database backup..."

# Create database backup
pg_dump -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" \
  --verbose --clean --if-exists --create \
  | gzip > "$BACKUP_FILE"

echo "Backup created: $BACKUP_FILE"

# Upload to S3
if [ -n "$S3_BUCKET" ]; then
  echo "Uploading backup to S3..."
  aws s3 cp "$BACKUP_FILE" "s3://$S3_BUCKET/database/"
  echo "Backup uploaded to S3"
fi

# Clean up old backups
echo "Cleaning up old backups..."
find "$BACKUP_DIR" -name "connect_by_snash_*.sql.gz" -mtime +"$RETENTION_DAYS" -delete

if [ -n "$S3_BUCKET" ]; then
  aws s3 ls "s3://$S3_BUCKET/database/" | \
    awk '{print $4}' | \
    while read -r file; do
      if [ "$(date -d "$(echo "$file" | sed 's/connect_by_snash_\([0-9]\{8\}\)_\([0-9]\{6\}\).sql.gz/\1 \2/' | sed 's/\([0-9]\{4\}\)\([0-9]\{2\}\)\([0-9]\{2\}\) \([0-9]\{2\}\)\([0-9]\{2\}\)\([0-9]\{2\}\)/\1-\2-\3 \4:\5:\6/')" +%s)" -lt "$(date -d "$RETENTION_DAYS days ago" +%s)" ]; then
        aws s3 rm "s3://$S3_BUCKET/database/$file"
      fi
    done
fi

echo "Database backup completed successfully"
```

### Kubernetes Backup (Velero)

```yaml
# velero-backup.yaml
apiVersion: velero.io/v1
kind: Backup
metadata:
  name: connect-by-snash-backup
  namespace: velero
spec:
  includedNamespaces:
  - connect-by-snash
  storageLocation: default
  volumeSnapshotLocations:
  - default
  ttl: 720h0m0s  # 30 days
  
---
apiVersion: velero.io/v1
kind: Schedule
metadata:
  name: connect-by-snash-daily-backup
  namespace: velero
spec:
  schedule: "0 2 * * *"  # Daily at 2 AM
  template:
    includedNamespaces:
    - connect-by-snash
    storageLocation: default
    volumeSnapshotLocations:
    - default
    ttl: 720h0m0s
```

### Disaster Recovery Plan

```bash
#!/bin/bash
# disaster-recovery.sh

set -e

echo "Starting disaster recovery process..."

# 1. Restore database from backup
echo "Restoring database..."
LATEST_BACKUP=$(aws s3 ls s3://connect-by-snash-backups/database/ | sort | tail -n 1 | awk '{print $4}')
aws s3 cp "s3://connect-by-snash-backups/database/$LATEST_BACKUP" /tmp/
gunzip "/tmp/$LATEST_BACKUP"
BACKUP_SQL_FILE="/tmp/${LATEST_BACKUP%.gz}"
psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -f "$BACKUP_SQL_FILE"

# 2. Restore Kubernetes resources
echo "Restoring Kubernetes resources..."
velero restore create --from-backup connect-by-snash-backup-$(date +%Y%m%d)

# 3. Verify application health
echo "Verifying application health..."
kubectl wait --for=condition=ready pod -l app=connect-by-snash -n connect-by-snash --timeout=300s

# 4. Run health checks
echo "Running health checks..."
kubectl exec -n connect-by-snash deployment/connect-by-snash -- python -c "import requests; print('Health check:', requests.get('http://localhost:8000/health').status_code)"

echo "Disaster recovery completed successfully"
```

## Troubleshooting

### Common Issues

#### Application Won't Start

```bash
# Check pod status
kubectl get pods -n connect-by-snash

# Check pod logs
kubectl logs -f deployment/connect-by-snash -n connect-by-snash

# Check events
kubectl get events -n connect-by-snash --sort-by='.lastTimestamp'

# Check resource usage
kubectl top pods -n connect-by-snash
```

#### Database Connection Issues

```bash
# Test database connectivity
kubectl exec -it deployment/connect-by-snash -n connect-by-snash -- \
  python -c "import psycopg2; conn = psycopg2.connect('$DATABASE_URL'); print('Database connection successful')"

# Check database logs
kubectl logs -f deployment/postgres -n connect-by-snash

# Check network policies
kubectl get networkpolicies -n connect-by-snash
```

#### Performance Issues

```bash
# Check resource limits
kubectl describe pod -l app=connect-by-snash -n connect-by-snash

# Monitor resource usage
kubectl top pods -n connect-by-snash --containers

# Check HPA status
kubectl get hpa -n connect-by-snash

# View metrics
kubectl exec -n connect-by-snash deployment/connect-by-snash -- \
  curl -s http://localhost:8000/metrics | grep -E "(cpu|memory|requests)"
```

### Debugging Commands

```bash
# Get all resources
kubectl get all -n connect-by-snash

# Describe deployment
kubectl describe deployment connect-by-snash -n connect-by-snash

# Check ingress
kubectl describe ingress -n connect-by-snash

# View secrets (without values)
kubectl get secrets -n connect-by-snash

# Check persistent volumes
kubectl get pv,pvc -n connect-by-snash

# View service endpoints
kubectl get endpoints -n connect-by-snash
```

### Log Analysis

```bash
# Application logs
kubectl logs -f deployment/connect-by-snash -n connect-by-snash --tail=100

# Database logs
kubectl logs -f deployment/postgres -n connect-by-snash --tail=100

# Redis logs
kubectl logs -f deployment/redis -n connect-by-snash --tail=100

# Ingress controller logs
kubectl logs -f deployment/nginx-ingress-controller -n ingress-nginx

# Export logs for analysis
kubectl logs deployment/connect-by-snash -n connect-by-snash --since=1h > app-logs.txt
```

### Performance Tuning

#### Database Optimization

```sql
-- Check slow queries
SELECT query, mean_time, calls, total_time
FROM pg_stat_statements
ORDER BY mean_time DESC
LIMIT 10;

-- Check index usage
SELECT schemaname, tablename, attname, n_distinct, correlation
FROM pg_stats
WHERE schemaname = 'public'
ORDER BY n_distinct DESC;

-- Analyze table statistics
ANALYZE;

-- Update PostgreSQL configuration
ALTER SYSTEM SET shared_buffers = '2GB';
ALTER SYSTEM SET effective_cache_size = '6GB';
ALTER SYSTEM SET work_mem = '10MB';
SELECT pg_reload_conf();
```

#### Application Optimization

```yaml
# Increase resource limits
resources:
  requests:
    memory: "4Gi"
    cpu: "1000m"
  limits:
    memory: "8Gi"
    cpu: "2000m"

# Adjust JVM settings (if applicable)
env:
- name: JAVA_OPTS
  value: "-Xms2g -Xmx6g -XX:+UseG1GC"

# Enable connection pooling
- name: DATABASE_POOL_SIZE
  value: "20"
- name: DATABASE_MAX_OVERFLOW
  value: "10"
```

## Maintenance

### Regular Maintenance Tasks

#### Weekly Tasks

```bash
#!/bin/bash
# weekly-maintenance.sh

# Update system packages
sudo apt update && sudo apt upgrade -y

# Clean up Docker images
docker system prune -f

# Vacuum database
kubectl exec -it deployment/postgres -n connect-by-snash -- \
  psql -U snash -d connect_by_snash -c "VACUUM ANALYZE;"

# Check disk usage
df -h
kubectl exec -it deployment/connect-by-snash -n connect-by-snash -- df -h

# Review logs for errors
kubectl logs deployment/connect-by-snash -n connect-by-snash --since=168h | grep -i error
```

#### Monthly Tasks

```bash
#!/bin/bash
# monthly-maintenance.sh

# Update Kubernetes cluster
kubectl version --short

# Review resource usage trends
kubectl top nodes
kubectl top pods -n connect-by-snash

# Check certificate expiration
kubectl get certificates -n connect-by-snash

# Review security updates
kubectl get vulnerabilityreports -A

# Backup verification
aws s3 ls s3://connect-by-snash-backups/database/ | tail -5
```

### Scaling Operations

#### Manual Scaling

```bash
# Scale application pods
kubectl scale deployment connect-by-snash --replicas=5 -n connect-by-snash

# Scale database (if using StatefulSet)
kubectl scale statefulset postgres --replicas=3 -n connect-by-snash

# Update HPA settings
kubectl patch hpa connect-by-snash-hpa -n connect-by-snash -p '{"spec":{"maxReplicas":30}}'
```

#### Cluster Scaling

```bash
# AWS EKS
aws eks update-nodegroup-config \
  --cluster-name connect-by-snash \
  --nodegroup-name standard-workers \
  --scaling-config minSize=3,maxSize=20,desiredSize=5

# Azure AKS
az aks nodepool scale \
  --resource-group connect-by-snash-rg \
  --cluster-name connect-by-snash-aks \
  --name nodepool1 \
  --node-count 5

# Google GKE
gcloud container clusters resize connect-by-snash \
  --num-nodes 5 \
  --zone us-central1-a
```

## Security Best Practices

### Container Security

```dockerfile
# Use minimal base images
FROM python:3.11-slim

# Create non-root user
RUN useradd --create-home --shell /bin/bash snash
USER snash

# Set security options
USER 1000:1000
WORKDIR /app

# Remove unnecessary packages
RUN apt-get remove --purge -y \
    wget curl \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

# Set read-only filesystem
RUN chmod -R 755 /app
```

### Network Security

```yaml
# Restrict ingress traffic
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress
  namespace: connect-by-snash
spec:
  podSelector: {}
  policyTypes:
  - Ingress

---
# Allow specific ingress
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-ingress-from-nginx
  namespace: connect-by-snash
spec:
  podSelector:
    matchLabels:
      app: connect-by-snash
  policyTypes:
  - Ingress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          name: ingress-nginx
    ports:
    - protocol: TCP
      port: 8000
```

### Secret Management

```bash
# Use external secret management
kubectl apply -f - <<EOF
apiVersion: external-secrets.io/v1beta1
kind: SecretStore
metadata:
  name: aws-secrets-manager
  namespace: connect-by-snash
spec:
  provider:
    aws:
      service: SecretsManager
      region: us-west-2
      auth:
        jwt:
          serviceAccountRef:
            name: external-secrets-sa
EOF

# Create external secret
kubectl apply -f - <<EOF
apiVersion: external-secrets.io/v1beta1
kind: ExternalSecret
metadata:
  name: app-secrets
  namespace: connect-by-snash
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: aws-secrets-manager
    kind: SecretStore
  target:
    name: app-secrets
    creationPolicy: Owner
  data:
  - secretKey: DATABASE_PASSWORD
    remoteRef:
      key: connect-by-snash/database
      property: password
EOF
```

## Support and Resources

### Documentation

- [API Documentation](../api/README.md)
- [Security Guide](../security/README.md)
- [Development Guide](../development/README.md)
- [Architecture Overview](../architecture/README.md)

### Community

- **GitHub**: [https://github.com/snash-world/connect-by-snash](https://github.com/snash-world/connect-by-snash)
- **Discord**: [https://discord.gg/snash-world](https://discord.gg/snash-world)
- **Documentation**: [https://docs.snash.world](https://docs.snash.world)
- **Support**: [support@snash.world](mailto:support@snash.world)

### Professional Support

- **Enterprise Support**: Available 24/7 with SLA guarantees
- **Professional Services**: Custom deployment and integration services
- **Training**: On-site and remote training programs
- **Consulting**: Architecture review and optimization services

### License

Connect by Snash is licensed under the MIT License. See [LICENSE](../../LICENSE) for details.

---

**© 2024 Snash World. All rights reserved.**