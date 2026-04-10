
# Customer Impact Scorecard — DevOps Architecture

## Service Topology

```
                        ┌─────────────┐
                        │   Nginx /   │
                        │   CDN       │
                        │   :443      │
                        └──────┬──────┘
                               │
                 ┌─────────────┴─────────────┐
                 │                           │
          /app/* │                    /api/* │
                 ▼                           ▼
        ┌────────────────┐          ┌────────────────┐
        │   Frontend     │          │   Backend      │
        │   (Static)     │          │   (FastAPI)    │
        │                │          │                │
        │   Vite Build   │          │   Uvicorn      │
        │   → dist/      │          │   :8001        │
        │   Served by    │          │   Workers: N   │
        │   Nginx/S3     │          │                │
        └────────────────┘          └───────┬────────┘
                                            │
                                            │ Snowflake SDK
                                            │ (read-only)
                                            ▼
                                   ┌────────────────┐
                                   │   Snowflake    │
                                   │   Warehouse    │
                                   │                │
                                   │   Role: READ   │
                                   │   RSA key-pair │
                                   └────────────────┘
```

---

## Current State vs Target

| Area | Current (Local Dev) | Target (Production) |
|------|-------------------|-------------------|
| Frontend | `npm run dev` on :5174 | Static build → Nginx / S3+CloudFront |
| Backend | `uvicorn --reload` on :8001 | Gunicorn + Uvicorn workers behind ALB |
| Secrets | `.env` file on disk | AWS Secrets Manager / HashiCorp Vault |
| RSA Key | Local PEM file | Vault PKI / Secrets Manager |
| Auth | Google OAuth 2.0 + JWT ✅ | JWT / SSO (Okta/Google) |
| DB Pooling | New connection per request | Connection pool (snowflake pooling / pgbouncer pattern) |
| Caching | None | Redis (query results, 5-15 min TTL) |
| Monitoring | None | Prometheus + Grafana / DataDog |
| Logging | stdout | Structured JSON → ELK / CloudWatch |
| CI/CD | Manual | GitHub Actions / Jenkins pipeline |
| Container | None | Docker Compose (dev) → K8s (prod) |
| Tests | None | pytest (backend) + Vitest (frontend) |

---

## Container Architecture

### Docker Compose (Development / Staging)

```
docker-compose.yml
│
├── frontend        (Node 20 → build → Nginx Alpine)
│   ├── Build stage: npm ci && npm run build
│   └── Serve stage: nginx:alpine serving dist/
│
├── backend         (Python 3.13-slim)
│   ├── pip install -r requirements.txt
│   └── gunicorn main:app -k uvicorn.workers.UvicornWorker
│
├── redis           (redis:7-alpine)
│   └── Query cache layer
│
└── nginx           (nginx:alpine)  [optional reverse proxy]
    ├── /           → frontend:80
    └── /api/       → backend:8001
```

### Dockerfiles

```dockerfile
# === backend/Dockerfile ===
FROM python:3.13-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# No secrets baked in — injected at runtime
ENV SNOWFLAKE_ACCOUNT=""
ENV SNOWFLAKE_USER=""
ENV SNOWFLAKE_WAREHOUSE=""
ENV SNOWFLAKE_DATABASE=""
ENV SNOWFLAKE_ROLE=""

EXPOSE 8001
CMD ["gunicorn", "main:app", \
     "-k", "uvicorn.workers.UvicornWorker", \
     "-b", "0.0.0.0:8001", \
     "-w", "4", \
     "--timeout", "120"]
```

```dockerfile
# === frontend/Dockerfile ===
FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
ARG VITE_API_URL=/api
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
```

---

## Request Flow (Production)

```
Client Browser
     │
     │  HTTPS :443
     ▼
┌─────────────────────────────────────────────────────┐
│                  LOAD BALANCER / CDN                 │
│               (ALB / CloudFront / Nginx)             │
│                                                      │
│  Static assets (JS/CSS/SVG) → S3 / Nginx            │
│  /api/*                      → Backend cluster       │
└─────────────────┬───────────────────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────────────────┐
│              BACKEND CLUSTER                         │
│                                                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐          │
│  │ Worker 1 │  │ Worker 2 │  │ Worker N │          │
│  │ Uvicorn  │  │ Uvicorn  │  │ Uvicorn  │          │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘          │
│       │              │              │                │
│       └──────────────┼──────────────┘                │
│                      │                               │
│                      ▼                               │
│              ┌──────────────┐                        │
│              │    Redis     │                        │
│              │  Cache Layer │                        │
│              │  TTL: 5-15m  │                        │
│              └──────┬───────┘                        │
│                     │ miss                           │
│                     ▼                                │
│              ┌──────────────┐                        │
│              │  Snowflake   │                        │
│              │  Connection  │                        │
│              │  Pool        │                        │
│              └──────────────┘                        │
└─────────────────────────────────────────────────────┘
```

---

## Secrets Management

```
Current (INSECURE):
┌──────────────┐
│    .env      │    ← plaintext on disk
│              │    ← RSA key as local file
│ PASSWORD=... │    ← committed risk
└──────────────┘

Target:
┌──────────────────────────────────────────────┐
│           Secrets Manager / Vault             │
│                                               │
│  snowflake/account    → CHALO-CHALOMOBILITY  │
│  snowflake/user       → service-account      │
│  snowflake/key        → RSA private key      │
│  snowflake/warehouse  → CORTEX_TEST          │
│  snowflake/role       → READONLY_ROLE        │
│  app/jwt-secret       → <random 256-bit>     │
│  redis/url            → redis://cache:6379   │
└──────────────────────────────────────────────┘
         │
         │  Injected at deploy time
         ▼
    Container ENV vars (never baked into image)
```

### config.py changes needed:

```python
# Current: loads from .env file
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

# Target: reads from ENV (injected by orchestrator)
# No dotenv needed — K8s secrets / ECS task def / Vault agent
# injects vars directly into container environment
```

---

## CI/CD Pipeline

```
┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
│  Commit  │────→│  Build   │────→│  Test    │────→│  Deploy  │
│  & Push  │     │  & Lint  │     │          │     │          │
└──────────┘     └──────────┘     └──────────┘     └──────────┘

Stage 1: BUILD & LINT
├─ Backend:  pip install → flake8 / ruff → mypy
├─ Frontend: npm ci → eslint → npm run build
└─ Docker:   docker build (both images)

Stage 2: TEST
├─ Backend:  pytest (unit + integration)
│            ├─ Mock Snowflake for unit tests
│            └─ Test Snowflake role for integration
├─ Frontend: vitest (component tests)
└─ API:      httpx TestClient (endpoint tests)

Stage 3: SECURITY
├─ Dependency scan (pip-audit / npm audit)
├─ SAST scan (bandit for Python, semgrep)
├─ Container scan (trivy)
└─ Secret detection (gitleaks)

Stage 4: DEPLOY
├─ Push images → ECR / GCR / Docker Hub
├─ dev:  auto-deploy on merge to develop
├─ staging: auto-deploy on merge to main
└─ prod: manual approval → rolling update
```

### GitHub Actions Example

```yaml
# .github/workflows/deploy.yml
name: Build & Deploy

on:
  push:
    branches: [main, develop]

jobs:
  backend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.13' }
      - run: pip install -r backend/requirements.txt
      - run: cd backend && python -m pytest tests/ -v
      - run: docker build -t scorecard-backend backend/
      - run: docker push $ECR_REPO/scorecard-backend:$SHA

  frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: '20' }
      - run: cd frontend && npm ci && npm run lint && npm run build
      - run: docker build -t scorecard-frontend frontend/
      - run: docker push $ECR_REPO/scorecard-frontend:$SHA

  deploy:
    needs: [backend, frontend]
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    steps:
      - run: kubectl set image deploy/scorecard-backend ...
      - run: kubectl set image deploy/scorecard-frontend ...
```

---

## Database Connection Architecture

```
Current:
┌──────────┐    new conn()     ┌───────────┐
│ Request  │──────────────────→│ Snowflake │
│          │←──────────────────│           │
│          │    close()        │           │
└──────────┘                   └───────────┘
  (1 connection per request — slow, no reuse)

Target:
┌──────────┐                   ┌───────────────┐    ┌───────────┐
│ Request  │──→ get_conn() ──→ │ Connection    │───→│ Snowflake │
│          │                   │ Pool (5-20)   │    │           │
│          │←── return_conn ←──│               │←───│           │
└──────────┘                   │ idle timeout  │    └───────────┘
                               │ health check  │
                               └───────────────┘
```

### db.py connection pooling:

```python
# Use snowflake-connector-python pooling
from snowflake.connector import DictCursor
from snowflake.connector.pooling import ConnectionPool

pool = ConnectionPool(
    pool_size=10,
    max_overflow=5,
    **SNOWFLAKE_CONFIG
)

def run_query(sql, params=None):
    _validate_readonly(sql)
    with pool.get_connection() as conn:
        cursor = conn.cursor(DictCursor)
        cursor.execute(sql, params or {})
        return pd.DataFrame(cursor.fetchall())
```

---

## Caching Strategy

```
┌──────────┐     ┌───────────────┐     ┌───────────┐
│ Request  │────→│  Redis Cache  │     │ Snowflake │
│          │     │               │     │           │
│ cache    │     │ HIT? ────→ return   │           │
│ key:     │     │               │     │           │
│ sha256(  │     │ MISS? ───────────→  │  query()  │
│  sql +   │     │       ←───────────  │           │
│  params  │     │  SET key TTL  │     │           │
│ )        │     │  return       │     │           │
└──────────┘     └───────────────┘     └───────────┘

Cache Keys:
├─ schedule-adherence:{hash(dates+routes)}    TTL: 10 min
├─ slot-adherence:{hash(route+dates)}         TTL: 10 min
├─ stop-detail:{trip_id}                      TTL: 30 min
├─ survey:{hash(dates+routes)}                TTL: 15 min
├─ trip-cancellation:{hash(dates+routes)}     TTL: 10 min
└─ routes-list                                TTL: 1 hour

Invalidation: TTL-based (no write operations = no manual invalidation)
```

---

## Monitoring & Observability

```
┌───────────────────────────────────────────────────────┐
│                   OBSERVABILITY STACK                   │
│                                                        │
│  ┌─────────────┐  ┌─────────────┐  ┌──────────────┐  │
│  │   METRICS   │  │    LOGS     │  │   TRACING    │  │
│  │ Prometheus  │  │ Structured  │  │ OpenTelemetry│  │
│  │ + Grafana   │  │ JSON → ELK  │  │ → Jaeger     │  │
│  └──────┬──────┘  └──────┬──────┘  └──────┬───────┘  │
│         │                │                │           │
│         ▼                ▼                ▼           │
│  ┌──────────────────────────────────────────────┐     │
│  │              DASHBOARDS                      │     │
│  │                                              │     │
│  │  API Latency (p50/p95/p99)                   │     │
│  │  Snowflake query time per endpoint           │     │
│  │  Cache hit rate                              │     │
│  │  Error rate (5xx)                            │     │
│  │  Active connections to Snowflake             │     │
│  │  Request throughput (req/s)                  │     │
│  │  Container CPU / Memory                      │     │
│  └──────────────────────────────────────────────┘     │
│                                                        │
│  ALERTS:                                               │
│  ├─ p95 latency > 5s                                   │
│  ├─ Error rate > 1%                                    │
│  ├─ Snowflake connection failures                      │
│  ├─ Cache miss rate > 80%                              │
│  └─ Container OOM / restart                            │
└───────────────────────────────────────────────────────┘
```

### Backend instrumentation:

```python
# Add to main.py
from prometheus_fastapi_instrumentator import Instrumentator
Instrumentator().instrument(app).expose(app, endpoint="/metrics")

# Structured logging
import structlog
logger = structlog.get_logger()

@app.middleware("http")
async def log_requests(request, call_next):
    start = time.time()
    response = await call_next(request)
    logger.info("request",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        duration_ms=round((time.time() - start) * 1000))
    return response
```

---

## Security Hardening

```
┌─────────────────────────────────────────────────────┐
│                 SECURITY LAYERS                      │
│                                                      │
│  Layer 1: NETWORK                                    │
│  ├─ HTTPS only (TLS 1.3)                            │
│  ├─ WAF rules (rate limiting, IP allow-list)         │
│  ├─ VPC: backend + Snowflake in private subnet       │
│  └─ No direct Snowflake access from internet         │
│                                                      │
│  Layer 2: AUTH & AUTHZ                               │
│  ├─ Google OAuth 2.0 (auth code flow)        ✅ DONE │
│  ├─ JWT tokens (12h expiry, HS256)           ✅ DONE │
│  ├─ Domain restriction (@chalo.com only)     ✅ DONE │
│  ├─ Auth middleware on all /api/* routes     ✅ DONE │
│  ├─ CORS: explicit origin whitelist          ✅ DONE │
│  ├─ Role-based access (admin / viewer)               │
│  └─ Token refresh flow                               │
│                                                      │
│  Layer 3: APPLICATION                                │
│  ├─ Read-only SQL validation (db.py)         ✅ DONE │
│  ├─ Parameterized queries (no SQL injection) ✅ DONE │
│  ├─ Input validation (FastAPI Query types)   ✅ DONE │
│  ├─ No secrets in code / images                      │
│  └─ Dependency scanning (pip-audit, npm audit)       │
│                                                      │
│  Layer 4: DATABASE                                   │
│  ├─ Snowflake role: SELECT-only grants               │
│  ├─ RSA key-pair auth (no password)          ✅ DONE │
│  ├─ Key rotation (90-day cycle)                      │
│  └─ Audit logging on Snowflake side                  │
└─────────────────────────────────────────────────────┘
```

---

## Authentication Architecture (Google OAuth 2.0)

```
┌──────────────┐     1. Click "Sign in with Google"     ┌──────────────┐
│   Browser    │ ──────────────────────────────────────→ │   Google     │
│   (React)    │                                         │   OAuth      │
│              │ ←─────────────────────────────────────  │   Server     │
│              │     2. Redirect with ?code=AUTH_CODE     │              │
└──────┬───────┘                                         └──────────────┘
       │
       │  3. POST /api/auth/google
       │     { code, redirect_uri }
       ▼
┌──────────────┐     4. Exchange code for tokens         ┌──────────────┐
│   FastAPI    │ ──────────────────────────────────────→ │   Google     │
│   Backend    │                                         │   Token API  │
│              │ ←─────────────────────────────────────  │              │
│              │     5. access_token                      └──────────────┘
│              │
│              │     6. GET /userinfo (access_token)      ┌──────────────┐
│              │ ──────────────────────────────────────→ │   Google     │
│              │ ←─────────────────────────────────────  │   UserInfo   │
│              │     7. { email, name, picture }          └──────────────┘
│              │
│              │     8. Validate @chalo.com domain
│              │     9. Create JWT (12h expiry)
│              │
└──────┬───────┘
       │
       │  10. { token: JWT, user: { email, name, picture } }
       ▼
┌──────────────┐
│   Browser    │     11. Store JWT in localStorage
│   (React)    │     12. Attach "Bearer <JWT>" to all API requests
│              │     13. 401 → clear token → redirect to login
└──────────────┘
```

### Key Files
```
backend/
├── auth.py                    # OAuth exchange, JWT create/verify, user extraction
├── routers/auth_router.py     # /api/auth/config, /api/auth/google, /api/auth/me
└── main.py                    # Auth middleware (protects /api/* routes)

frontend/
├── src/components/LoginPage.jsx  # Google sign-in button + callback handler
├── src/api/client.js             # Axios interceptor (JWT attach + 401 handler)
└── src/App.jsx                   # Auth gate (LoginPage vs Dashboard)
```

### Auth Middleware Flow
```
Request → /api/*
     │
     ├─ OPTIONS (preflight)?  → SKIP → call_next()
     ├─ PUBLIC_PATHS?         → SKIP → call_next()
     │   (/api/health, /api/auth/config, /api/auth/google)
     ├─ No GOOGLE_CLIENT_ID?  → SKIP → call_next()  (dev mode)
     │
     └─ Extract Bearer token
        ├─ Valid JWT?   → call_next()
        └─ Invalid?    → 401 Unauthorized
```

### Environment Variables
```
GOOGLE_CLIENT_ID=<from Google Cloud Console>
GOOGLE_CLIENT_SECRET=<from Google Cloud Console>
JWT_SECRET=<random secret for signing tokens>
JWT_EXPIRY_HOURS=12
ALLOWED_EMAIL_DOMAINS=chalo.com
CORS_ORIGINS=http://localhost:5174
```

---

## AWS ECS Fargate Hosting (Production)

### Why Fargate
- App is I/O-bound (waiting on Snowflake), not CPU-bound
- Dashboard traffic is bursty (work hours) — pay per task, no idle EC2
- No instance patching, no AMI management

### Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                        Route 53                               │
│                  scorecard.chalo.com                           │
└─────────────────────────┬────────────────────────────────────┘
                          │
┌─────────────────────────▼────────────────────────────────────┐
│                     CloudFront                                │
│                                                               │
│  Origin 1: S3 bucket (frontend static build)                  │
│    /*           → s3://scorecard-frontend-prod/index.html     │
│    /assets/*    → s3://scorecard-frontend-prod/assets/        │
│                                                               │
│  Origin 2: ALB (backend API)                                  │
│    /api/*       → ALB → ECS backend tasks                     │
└─────────────────────────┬────────────────────────────────────┘
                          │
┌─────────────────────────▼────────────────────────────────────┐
│  VPC: 10.0.0.0/16                                             │
│                                                               │
│  ┌─── Public Subnets (2 AZs) ───┐                            │
│  │  ALB (Application Load Balancer)                           │
│  │  :443 HTTPS → Target Group :8001                           │
│  │  Health: GET /api/health (interval 30s)                    │
│  └───────────────┬───────────────┘                            │
│                  │                                             │
│  ┌─── Private Subnets (2 AZs) ──┐                            │
│  │                               │                            │
│  │  ECS Cluster (Fargate)        │                            │
│  │  ┌────────┐  ┌────────┐      │                            │
│  │  │ Task 1 │  │ Task 2 │      │                            │
│  │  │ 0.5cpu │  │ 0.5cpu │      │                            │
│  │  │ 1GB    │  │ 1GB    │      │                            │
│  │  │ :8001  │  │ :8001  │      │                            │
│  │  └────┬───┘  └────┬───┘      │                            │
│  │       │            │          │                            │
│  │  ┌────▼────────────▼────┐     │                            │
│  │  │  ElastiCache Redis   │     │                            │
│  │  │  cache.t3.micro      │     │                            │
│  │  └──────────────────────┘     │                            │
│  └───────────────┬───────────────┘                            │
│                  │                                             │
│  ┌─── NAT Gateway ──┐                                        │
│  │  Outbound only    │  → Snowflake (HTTPS)                   │
│  └───────────────────┘                                        │
└───────────────────────────────────────────────────────────────┘
```

### ECS Task Definition

```json
{
  "family": "scorecard-backend",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "512",
  "memory": "1024",
  "executionRoleArn": "arn:aws:iam::<acct>:role/ecsTaskExecutionRole",
  "taskRoleArn": "arn:aws:iam::<acct>:role/scorecard-task-role",
  "containerDefinitions": [
    {
      "name": "backend",
      "image": "<acct>.dkr.ecr.ap-south-1.amazonaws.com/scorecard-backend:latest",
      "portMappings": [
        { "containerPort": 8001, "protocol": "tcp" }
      ],
      "healthCheck": {
        "command": ["CMD-SHELL", "curl -f http://localhost:8001/api/health || exit 1"],
        "interval": 30,
        "timeout": 5,
        "retries": 3,
        "startPeriod": 15
      },
      "secrets": [
        { "name": "SNOWFLAKE_ACCOUNT",   "valueFrom": "arn:aws:secretsmanager:ap-south-1:<acct>:secret:scorecard/snowflake:account::" },
        { "name": "SNOWFLAKE_USER",      "valueFrom": "arn:aws:secretsmanager:ap-south-1:<acct>:secret:scorecard/snowflake:user::" },
        { "name": "SNOWFLAKE_PASSWORD",  "valueFrom": "arn:aws:secretsmanager:ap-south-1:<acct>:secret:scorecard/snowflake:password::" },
        { "name": "SNOWFLAKE_WAREHOUSE", "valueFrom": "arn:aws:secretsmanager:ap-south-1:<acct>:secret:scorecard/snowflake:warehouse::" },
        { "name": "SNOWFLAKE_DATABASE",  "valueFrom": "arn:aws:secretsmanager:ap-south-1:<acct>:secret:scorecard/snowflake:database::" },
        { "name": "SNOWFLAKE_ROLE",      "valueFrom": "arn:aws:secretsmanager:ap-south-1:<acct>:secret:scorecard/snowflake:role::" }
      ],
      "environment": [
        { "name": "REDIS_URL", "value": "redis://scorecard-cache.xxxxx.aps1.cache.amazonaws.com:6379" },
        { "name": "CORS_ORIGINS", "value": "https://scorecard.chalo.com" }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/scorecard-backend",
          "awslogs-region": "ap-south-1",
          "awslogs-stream-prefix": "backend"
        }
      }
    }
  ]
}
```

### ECS Service Config

```
Service: scorecard-backend-svc
├─ Launch type:     FARGATE
├─ Platform ver:    LATEST
├─ Desired count:   2
├─ Min tasks:       1  (scale-in off-hours)
├─ Max tasks:       4  (scale-out peak)
├─ Subnets:         private-a, private-b
├─ Security Group:  allow 8001 from ALB SG only
├─ Load Balancer:   ALB target group (port 8001)
├─ Health check:    /api/health (30s interval, 3 retries)
├─ Deploy strategy: Rolling update (min 50%, max 200%)
└─ Auto-scaling:    CPU target 70%, scale-out 60s, scale-in 300s
```

### Sizing Rationale

| Property | Value | Why |
|----------|-------|-----|
| CPU | 512 (0.5 vCPU) | I/O-bound (Snowflake wait), not CPU-bound |
| Memory | 1024 MB (1 GB) | Pandas DFs for ~130 routes × 7 days fit in ~200MB, 1GB gives headroom |
| Desired count | 2 | Zero-downtime rolling deploys, 1 can handle all traffic |
| Min tasks | 1 | Off-hours scale-down to save cost |
| Max tasks | 4 | Peak load (multiple concurrent drill-downs) |
| Region | ap-south-1 (Mumbai) | Closest to Chalo users + Snowflake |

### Frontend: S3 + CloudFront (no container needed)

```
S3 Bucket: scorecard-frontend-prod
├── index.html
├── assets/
│   ├── index-<hash>.js       (Vite content-hashed)
│   ├── index-<hash>.css
│   └── *.svg

CloudFront:
├── Default root:     index.html
├── Error pages:      403/404 → /index.html (SPA routing)
├── Cache policy:     CachingOptimized for /assets/*
├── Origin shield:    ap-south-1
├── Price class:      PriceClass_200 (Asia + US + EU)
├── Custom domain:    scorecard.chalo.com
└── ACM certificate:  *.chalo.com
```

### Cost Estimate (Monthly, ap-south-1)

| Resource | Spec | ~Cost/mo |
|----------|------|----------|
| Fargate (2 tasks avg) | 0.5 vCPU, 1GB, 24/7 | ~$30 |
| ALB | ~1 LCU avg | ~$18 |
| S3 + CloudFront | <1GB static, low traffic | ~$2 |
| ElastiCache | cache.t3.micro, 1 node | ~$13 |
| NAT Gateway | 1, low data transfer | ~$35 |
| CloudWatch Logs | ~5GB/mo | ~$3 |
| Secrets Manager | 6 secrets | ~$3 |
| **Total** | | **~$104/mo** |

> Drop Redis + use 1 Fargate task to bring it down to **~$60/mo** for initial launch.

---

## Environment Promotion

```
┌──────────────────────────────────────────────────────────┐
│                                                          │
│   DEV (local)          STAGING              PROD         │
│                                                          │
│   ┌──────────┐     ┌──────────┐       ┌──────────┐     │
│   │ docker   │     │ K8s      │       │ K8s      │     │
│   │ compose  │     │ namespace│       │ namespace│     │
│   │          │     │ staging  │       │ prod     │     │
│   │ :5174    │     │          │       │          │     │
│   │ :8001    │     │ 1 replica│       │ 3 replica│     │
│   └──────────┘     └──────────┘       └──────────┘     │
│                                                          │
│   Snowflake:        Snowflake:         Snowflake:        │
│   CORTEX_TEST       STAGING_WH         PROD_WH          │
│   Role: STREAMLIT   Role: STAGING_RO   Role: PROD_RO    │
│                                                          │
│   merge to ──────→  auto-deploy  ────→ manual approve   │
│   develop            to staging         + deploy          │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

---

## Performance Bottlenecks & Fixes

```
BOTTLENECK                          FIX                        PRIORITY
──────────                          ───                        ────────
1 Snowflake conn per request   →  Connection pooling           HIGH
No query caching               →  Redis (TTL 5-15 min)         HIGH
schedule-adherence runs 3      →  Parallel async queries       MEDIUM
  queries sequentially            (asyncio.gather)
Large CSV loaded on import     →  Cache in memory / DB table   LOW
Frontend hardcoded API URL     →  VITE_API_URL env variable    HIGH
No gzip on API responses       →  Uvicorn + gzip middleware    LOW
Full DataFrame returned        →  Pagination / server-side     MEDIUM
  (all routes at once)            filtering for large datasets
```

---

## Runbook: Local Development

```bash
# 1. Clone & setup
git clone git@github.com:dishant-hallikeri/customer-impact-scorecard.git
cd customer-impact-scorecard

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example ../.env   # fill in Snowflake creds
uvicorn main:app --host 0.0.0.0 --port 8001 --reload

# 3. Frontend (separate terminal)
cd frontend
npm install
npm run dev               # → http://localhost:5174

# 4. Verify
curl http://localhost:8001/api/health
# → {"status": "ok"}
```

## Runbook: Docker Compose (Target)

```bash
# Build & run everything
docker-compose up --build -d

# Logs
docker-compose logs -f backend

# Scale backend workers
docker-compose up -d --scale backend=3

# Stop
docker-compose down
```

---

## File Ownership

```
backend/
├── config.py              # Platform/DevOps — secrets loading
├── db.py                  # Platform/DevOps — connection mgmt, pooling
├── main.py                # Platform/DevOps — CORS, middleware, health
├── routers/               # Backend Dev — business logic
└── queries/               # Data/Analytics — SQL definitions

frontend/
├── vite.config.js         # Platform/DevOps — build config
├── src/api/client.js      # Backend Dev — API integration
└── src/components/        # Frontend Dev — UI components

docker-compose.yml             # Platform/DevOps — local multi-service
.gitignore                     # Platform/DevOps — secrets exclusion

backend/
├── Dockerfile                 # Platform/DevOps — Python 3.13-slim + gunicorn
└── .dockerignore              # Platform/DevOps — exclude .env, __pycache__

frontend/
├── Dockerfile                 # Platform/DevOps — Node build → Nginx serve
├── nginx.conf                 # Platform/DevOps — SPA routing + gzip + cache
└── .dockerignore              # Platform/DevOps — exclude node_modules
```
