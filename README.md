# Go Microservice Delivery with GitHub Actions and Helm

An independent, local-first portfolio project for containerizing Go microservices, validating them in CI, and delivering a reproducible Helm release to Kubernetes. It covers the Go container, build-pipeline and Kubernetes deployment exercises in the AI-driven engineering bootcamp brief. EKS provisioning, cloud registry publication and GitOps promotion are separate follow-up milestones.

## Architecture

```mermaid
flowchart LR
    C[Code change] --> CI[GitHub Actions: vet, race tests, build]
    CI --> I[Non-root container image]
    I --> H[Helm release in local Kind]
    H --> S[ClusterIP service]
    S --> P1[Go API replica 1]
    S --> P2[Go API replica 2]
```

The API exposes `GET /healthz`, `GET /readyz` and `GET /version`. It uses the Go standard library, bounded HTTP timeouts and graceful SIGTERM shutdown. The chart uses readiness/liveness probes, resource limits, a read-only root filesystem, a non-root UID, dropped capabilities and no service account token.

## Local development

Requires Go 1.26, Docker, Helm and Kind with a matching Kubernetes client.

```bash
go vet ./...
go test -race -cover ./...
helm lint chart
docker build -t go-eks-api:local .
docker run --rm -p 127.0.0.1:8080:8080 -e APP_VERSION=local go-eks-api:local
```

In another terminal, query `curl http://127.0.0.1:8080/version`. Expected JSON includes `"version":"local"`.

## Disposable Kubernetes deployment

```bash
kind create cluster --name go-lab --image kindest/node:v1.34.3 --kubeconfig ./go-lab.kubeconfig
kind load docker-image --name go-lab go-eks-api:local
helm --kubeconfig ./go-lab.kubeconfig upgrade --install go-lab chart --namespace go-lab --create-namespace --wait
kubectl --kubeconfig ./go-lab.kubeconfig -n go-lab port-forward service/go-lab-api 18082:8080
```

Query `http://127.0.0.1:18082/version`. On Apple Silicon, if multi-platform load fails, save the ARM64 image using `docker image save --platform linux/arm64 -o go-api.tar go-eks-api:local` and use `kind load image-archive --name go-lab go-api.tar` instead. Delete only the disposable cluster when finished: `kind delete cluster --name go-lab --kubeconfig ./go-lab.kubeconfig`.

CI validates formatting, race tests, container build and Helm rendering. It does not push images or deploy to EKS. Production requires approved infrastructure, image provenance, environment promotion, monitoring and rollback policies.

## Verified results — 26 November 2026

- Go 1.26.5: unit tests, race checks and `go vet` passed; 44% statement coverage (server lifecycle and signal handling are not covered by these unit tests).
- Docker: build succeeded, the version endpoint returned the supplied version, and runtime UID/GID was `10001:10001`.
- Kind Kubernetes v1.34.3: Helm chart installed successfully, two replicas Ready, and the ClusterIP service returned the expected version via local port forwarding.
- No EKS resources or registry pushes were performed.

## Local application metrics and alerting

`GET /metrics` exposes request counters and cumulative duration per fixed route/status label. Unknown paths are grouped under `other` and the metrics scrape endpoint is not counted; raw request paths and payloads are not recorded. The standard-library implementation is concurrency-safe and intentionally limited to these simple counters.

```bash
go vet ./...
go test -race -cover ./...
bash monitoring/verify.sh
```

The isolated Compose test builds the Go API, runs Prometheus v3.16.0 with no published ports, validates the alert rule, sends synthetic success and 404 requests, and checks the real Prometheus query API for the expected counters and firing alert. Verified 29 November 2026: Go vet/race passed at 75% statement coverage, both synthetic misses were counted under `other`, the successful route was scraped and `SyntheticHTTPNotFound` fired. No Alertmanager, notification, production SLO or external telemetry is configured. The cumulative-count alert is an educational fixture, not a production error-rate rule. See [Prometheus alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/).

## Integrated server, database and application monitoring

```bash
bash monitoring/full/verify.sh
```

The optional local Compose project runs the Go service, PostgreSQL 16.16, PostgreSQL Exporter 0.20.1, Node Exporter 1.12.1, Prometheus and Grafana. The exporter uses a separately generated, non-superuser database role granted `pg_monitor`; the script initializes it after the disposable database is ready. The node exporter collects Linux CPU, memory and load metrics visible inside the Docker VM/container, without host mounts, Docker socket, host networking or elevated capabilities. All services are internal and the lab uses a randomly generated Grafana administrator password.

Verified 30 November 2026: all three scrape targets were up; real Linux memory/CPU series, PostgreSQL `pg_up=1` and exactly one successful Go version request were returned by Prometheus and Grafana's authenticated data-source proxy. The three-panel dashboard provisioned successfully. The monitoring role was not a superuser or role administrator and an application-table write was refused. The first test revealed a Docker Desktop mounted-script execution issue; explicit initialization after database readiness corrected it and the full test passed. No real Mac host metrics, production database, external monitoring, long-term storage or SLA is claimed. CI repeats the fixture.
