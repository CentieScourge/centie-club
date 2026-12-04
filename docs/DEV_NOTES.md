# Notes from Raushan K. (Dev, 43758)

## My part (Dev)

- Dockerfile + docker-compose.yml: one-command local start of the stack (web + PostgreSQL).
- docker-entrypoint.sh: waits for DB, runs migrations and collectstatic on container start.
- GitHub Actions CI: `manage.py check`, migrations check, tests, Docker image build on every PR.
- Smoke tests (`portal/tests.py`): public pages respond 200, admin and login pages are reachable.
- CONTRIBUTING.md: branch/PR workflow for the team.

## How to run locally

```bash
cp .env.example .env        # set DB_HOST=db, DEBUG=True
docker compose up -d --build
docker compose exec web python manage.py createsuperuser
# open http://localhost:8000  and  http://localhost:8000/admin/
```

## How to run tests

```bash
python manage.py test        # needs PostgreSQL reachable per .env
# or inside Docker:
docker compose exec web python manage.py test
```

## Backlog

- Enable `map/` page (route is commented out in `portal/urls.py`).
- Add HTTPS (certbot) to nginx config.
- Add more unit tests for models and forms.

## Project Activity 2 (Dev part)

- Metrics for Prometheus: `django-prometheus` middleware, endpoint `/metrics`
  (requests, response codes, latency per view, process CPU/memory).
- `/healthz/` endpoint for the Kubernetes liveness/startup probes.
- `POD_IP` is added to `ALLOWED_HOSTS`, because probes and Prometheus call the pod by IP.
- `python manage.py safe_migrate`: migrations under a PostgreSQL advisory lock, so two
  replicas starting together do not migrate in parallel (used in `docker-entrypoint.sh`).
- 3 new tests (12 in total): healthz, metrics endpoint, safe_migrate.
- CI/CD pipeline (`.github/workflows/ci.yml`), 4 jobs:
  1. Django checks and tests;
  2. Docker image build, push to `ghcr.io/centiescourge/centie-club` (on push to dev/main);
  3. deploy to a temporary Kubernetes cluster (kind) inside the runner: application +
     PostgreSQL + Prometheus + Grafana, smoke tests, rolling update test;
  4. rolling update of the real cluster on push to `main` (needs secret `KUBE_CONFIG`),
     automatic rollback if the new version does not become ready.
