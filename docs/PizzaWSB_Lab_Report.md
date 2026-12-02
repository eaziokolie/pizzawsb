# Infrastructure as Code (Terraform & Render) and Kubernetes Orchestration Lab Report

**Application:** PizzaWSB (Containerized Python/Flask + PostgreSQL Web Application)  
**Technologies:** Docker, GitHub Container Registry (GHCR), Terraform (`render-oss/render`), Render Cloud, Kubernetes (Killercoda Multi-Node Cluster)

---

## 1. Objective

The objective of this lab is to provision and manage cloud infrastructure declaratively using **Terraform** (Infrastructure as Code) on **Render**, and to deploy, scale, heal, and update a containerized multi-tier application (**PizzaWSB** + **PostgreSQL**) on a multi-node **Kubernetes** cluster.

---

## 2. Part 1: Terraform & Render (Infrastructure as Code)

### 2.1 Architecture & Configuration (`terraform/`)

A modular Terraform configuration was created in the `terraform/` directory using the official `render-oss/render` provider (`~> 1.9.0`):

- **`versions.tf` & `providers.tf`**: Pin Terraform `>= 1.5.0` and authenticate the Render provider via sensitive input variables (`render_api_key`, `render_owner_id`).
- **`variables.tf` & `terraform.tfvars.example`**: Parameterize region, plans, PostgreSQL version, GHCR image URL/tag, and runtime environment variables (`app_version`, `banner_message`). Secrets are isolated in `terraform.tfvars` (excluded from version control and `.zip` archives via `.gitignore`).
- **`main.tf`**:
  - `render_postgres.pizzawsb_db`: Provisions a managed PostgreSQL 16 database (`pizzawsb`, user `pizzawsb_user`).
  - `render_web_service.pizzawsb_web`: Provisions a Docker Web Service pulling the pre-built image from **GHCR** (`runtime_source.image`), with health check `/healthz` and `DATABASE_URL` dynamically wired to `render_postgres.pizzawsb_db.connection_info.internal_connection_string`.
- **`outputs.tf`**: Exposes `web_service_url`, `web_service_id`, `postgres_id`, and `postgres_internal_url` (marked `sensitive = true`).

### 2.2 Terraform Lifecycle Execution

1. **Initialization & Validation:**
   ```bash
   cd terraform
   terraform init
   terraform validate
   ```
   > **[Insert Screenshot 1: `terraform init` and `terraform validate` output]**

2. **Planning & Provisioning:**
   ```bash
   terraform plan -out=tfplan
   terraform apply tfplan
   ```
   > **[Insert Screenshot 2: `terraform plan` and `terraform apply` completion + outputs]**

   > **[Insert Screenshot 3: Render Dashboard showing `pizzawsb-postgres` and `pizzawsb-web` live]**

3. **In-Place Update:**
   Modified `app_version` (`1.0.0` → `1.1.0`) and `banner_message` without recreating the database or web service:
   ```bash
   terraform apply -var="app_version=1.1.0" -var="banner_message=PizzaWSB Updated In-Place via Terraform!"
   ```
   > **[Insert Screenshot 4: `terraform apply` showing `1 to change, 0 to destroy` (in-place update) and updated PizzaWSB web page]**

4. **Teardown (`terraform destroy`):**
   ```bash
   terraform destroy
   ```
   > **[Insert Screenshot 5: `terraform destroy` output confirming all Render resources removed]**

---

## 3. Part 2: Kubernetes Lab (Killercoda Multi-Node Cluster)

### 3.1 Manifest Deployment (`k8s/`)

Seven declarative YAML manifests were created in `k8s/` and deployed into the dedicated `pizzawsb` namespace:

| File | Resource | Purpose |
| :--- | :--- | :--- |
| `00-namespace.yaml` | `Namespace` | Isolates PizzaWSB resources in `pizzawsb` |
| `01-postgres-secret.yaml` | `Secret` | Stores PostgreSQL credentials and `DATABASE_URL` |
| `02-postgres-deployment.yaml` | `Deployment` | Runs `postgres:16-alpine` with `pg_isready` probes |
| `03-postgres-service.yaml` | `Service (ClusterIP)` | Internal DNS `postgres-service:5432` |
| `04-pizzawsb-configmap.yaml` | `ConfigMap` | Stores `PORT`, `APP_VERSION`, `BANNER_MESSAGE` |
| `05-pizzawsb-deployment.yaml` | `Deployment` | Runs `pizzawsb-web` with `RollingUpdate` (`maxUnavailable: 0`, `maxSurge: 1`), HTTP `/healthz` probes, and pod anti-affinity across nodes |
| `06-pizzawsb-service.yaml` | `Service (NodePort)` | Exposes `pizzawsb-web` on port `80` / NodePort `30080` |

```bash
kubectl apply -f k8s/
kubectl get pods,svc,endpoints -n pizzawsb -o wide
```
> **[Insert Screenshot 6: Multi-node `kubectl get nodes` and `kubectl get pods -n pizzawsb -o wide`]**

### 3.2 Core Advantages Experiments

#### Experiment 1: Self-Healing
A running `pizzawsb-web` pod was forcefully deleted to simulate a container/node crash:
```bash
POD=$(kubectl get pods -n pizzawsb -l app=pizzawsb-web -o jsonpath='{.items[0].metadata.name}')
kubectl delete pod "$POD" -n pizzawsb
kubectl get pods -n pizzawsb -o wide
kubectl get events -n pizzawsb --sort-by='.lastTimestamp'
```
**Observed Behavior:** The ReplicaSet controller immediately detected the discrepancy between desired state (`replicas: 2`) and actual state (`1`), scheduling and starting a replacement pod automatically until its `/healthz` readiness probe succeeded.

> **[Insert Screenshot 7: `kubectl delete pod`, recreated pod list, and `kubectl get events` showing `Killing` → `SuccessfulCreate` → `Scheduled` → `Started`]**

#### Experiment 2: Horizontal Scaling & Load Balancing
The web tier was scaled from 2 to 4 replicas across the multi-node cluster:
```bash
kubectl scale deployment/pizzawsb-web -n pizzawsb --replicas=4
kubectl get endpoints pizzawsb-service -n pizzawsb
kubectl run curl-lb --rm -i --restart=Never -n pizzawsb --image=curlimages/curl:8.10.1 -- \
  sh -c 'for i in $(seq 1 12); do curl -s http://pizzawsb-service/api/info; echo ""; done'
```
**Observed Behavior:** `pizzawsb-service` automatically updated its `Endpoints` list with all 4 Pod IPs. Repeated requests to `http://pizzawsb-service/api/info` returned distinct pod `hostname` values, proving kube-proxy distributed incoming HTTP traffic across all healthy replicas.

> **[Insert Screenshot 8: `kubectl get pods -o wide`, `kubectl get endpoints`, and `curl` load-balancing output across 4 pods]**

#### Experiment 3: Zero-Downtime Rolling Update
A live configuration update was triggered using `kubectl set env`:
```bash
kubectl set env deployment/pizzawsb-web -n pizzawsb \
  APP_VERSION=2.0.0 \
  BANNER_MESSAGE="PizzaWSB v2.0 — Zero-Downtime Rolling Update!"
kubectl rollout status deployment/pizzawsb-web -n pizzawsb
kubectl rollout history deployment/pizzawsb-web -n pizzawsb
```
**Observed Behavior:** Because the Deployment specifies `maxUnavailable: 0` and `maxSurge: 1` along with a `/healthz` readiness probe, Kubernetes spun up new `v2.0.0` pods and waited for them to pass readiness checks before terminating old `v1.0.0` pods one by one, ensuring zero downtime and retaining rollback capability (`kubectl rollout undo`).

> **[Insert Screenshot 9: `kubectl rollout status`, `kubectl rollout history`, and `/api/info` returning `version: 2.0.0`]**

---

## 4. Analytical Conclusions

1. **Declarative Reproducibility (Terraform):** Describing Render infrastructure in HCL eliminates manual dashboard drift. State tracking (`terraform.tfstate`) enabled an exact in-place update of environment variables without recreating the underlying PostgreSQL instance, and `terraform destroy` guaranteed clean teardown with zero orphaned resources.
2. **Security & Secret Hygiene:** Separating sensitive credentials (`render_api_key`, `render_owner_id`) into an untracked `terraform.tfvars` file and marking outputs as `sensitive = true` prevents accidental credential leakage in source control or submission archives.
3. **Kubernetes Resilience vs. PaaS Simplicity:** While Render + Terraform minimizes operational overhead for standard web apps and managed databases, Kubernetes provides fine-grained control over multi-node scheduling, automated sub-minute self-healing via the reconciliation loop, instant horizontal scaling with automatic Service Endpoint updates, and probe-gated zero-downtime rolling updates.
4. **End-to-End Portability:** Packaging PizzaWSB as a stateless, 12-factor OCI container image (configured purely via `DATABASE_URL`, `PORT`, `APP_VERSION`, and `BANNER_MESSAGE`) allowed the exact same container image to run seamlessly on local Docker Compose, Render Cloud via GHCR, and a multi-node Kubernetes cluster.
