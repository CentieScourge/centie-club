# Kubernetes and monitoring notes

Project Activity 2: the portal runs in Kubernetes with Prometheus and Grafana.

## What is in `k8s/`

| File | What it creates |
|---|---|
| `namespace.yaml` | namespaces `cityhall` (application) and `monitoring` |
| `web-configmap.yaml` | non-secret settings of Django (hosts, DB address) |
| `postgres.yaml` | PostgreSQL 16: StatefulSet + 1 Gi volume + Service `cityhall-db` |
| `web.yaml` | Django/Gunicorn: Deployment with 2 replicas, **RollingUpdate**, probes, Service `cityhall-web` (NodePort 30080) |
| `monitoring/prometheus*.y*ml`, `alerts.yml` | Prometheus: RBAC, scrape config with pod auto-discovery, 4 alert rules, Service (NodePort 30090) |
| `monitoring/grafana*.y*ml`, `dashboards/` | Grafana with a ready data source and the dashboard "City Hall portal - overview" (NodePort 30030) |
| `create-secrets.sh` | creates the Secrets with random passwords (secrets are not stored in Git) |
| `kustomization.yaml` | puts everything together: `kubectl apply -k k8s` |

## Deploy

Needs a cluster (minikube, kind or k3s) and `kubectl`.

```bash
sh k8s/create-secrets.sh        # once
kubectl apply -k k8s
kubectl -n cityhall rollout status deployment/cityhall-web
kubectl get pods -A
```

The image `ghcr.io/centiescourge/centie-club` is built and pushed by GitHub Actions
(tags: `sha-<commit>`, `dev`, and `latest` from `main`). To run the `dev` build:

```bash
kubectl -n cityhall set image deployment/cityhall-web web=ghcr.io/centiescourge/centie-club:dev
```

minikube without the registry - build the image inside the cluster:

```bash
minikube image build -t ghcr.io/centiescourge/centie-club:latest .
```

Create the first admin user:

```bash
kubectl -n cityhall exec -it deployment/cityhall-web -- python manage.py createsuperuser
```

## Open the services

```bash
kubectl -n cityhall   port-forward svc/cityhall-web 8080:8000   # http://localhost:8080
kubectl -n monitoring port-forward svc/prometheus   9090:9090   # http://localhost:9090
kubectl -n monitoring port-forward svc/grafana      3000:3000   # http://localhost:3000
```

Grafana login is `admin`, the password:

```bash
kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.password}' | base64 -d; echo
```

Kubernetes dashboard: `minikube dashboard` (minikube), or for other clusters

```bash
kubectl apply -f https://raw.githubusercontent.com/kubernetes/dashboard/v2.7.0/aio/deploy/recommended.yaml
kubectl -n kubernetes-dashboard port-forward svc/kubernetes-dashboard 8443:443   # https://localhost:8443
```

## Deployment type: rolling update

`web.yaml` sets `strategy: RollingUpdate` with `maxSurge: 1`, `maxUnavailable: 0`:
Kubernetes starts one new pod, waits until its readiness probe passes, only then
removes one old pod. The site stays available during the update.

```bash
kubectl -n cityhall set image deployment/cityhall-web web=ghcr.io/centiescourge/centie-club:sha-xxxxxxx
kubectl -n cityhall rollout status  deployment/cityhall-web    # watch the update
kubectl -n cityhall rollout history deployment/cityhall-web    # list of revisions
kubectl -n cityhall rollout undo    deployment/cityhall-web    # roll back
```

## Automatic deploy from GitHub Actions (CD)

The job "4. Deploy to cluster" runs on every push to `main`. It needs the repository
secret `KUBE_CONFIG` (Settings -> Secrets and variables -> Actions) with the kubeconfig
of the cluster in base64: `base64 -w0 ~/.kube/config`. The cluster API must be reachable
from the internet. Without the secret the job is skipped and the deploy is done by hand
with the commands above.

## Good to know

- Django answers `400 Bad Request` when the site is opened by a host that is not in
  `ALLOWED_HOSTS` (`web-configmap.yaml`). After a change: `kubectl apply -k k8s` and
  `kubectl -n cityhall rollout restart deployment/cityhall-web`.
- `/metrics` must not be public. If the old Nginx on the server proxies the site, add
  `location /metrics { deny all; }` to the server block.
- Prometheus and Grafana keep their data in `emptyDir`: history is lost when the pod is
  recreated. The data source and the dashboard are restored from the ConfigMaps.
- The media volume is `ReadWriteOnce`: fine for a single-node cluster; a multi-node
  cluster needs shared storage (NFS / object storage).
- Do not run `create-secrets.sh` after deleting only the secret: PostgreSQL keeps the old
  password inside its volume. Full reset: `kubectl delete namespace cityhall monitoring`.

## Backlog

- Ingress with TLS instead of NodePort / the host Nginx.
- Alertmanager with notifications to Telegram or e-mail.
- Persistent volumes for Prometheus and Grafana, PostgreSQL backups.
- HorizontalPodAutoscaler for the web Deployment.
