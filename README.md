# PizzaWSB — Terraform (Render) & Kubernetes Orchestration Lab

Standalone cloud infrastructure and container orchestration project implementing **PizzaWSB** (Flask + PostgreSQL) with **Terraform (Render IaC)** and **Kubernetes** manifests.

## Project Structure

```text
pizzawsb/
├── app/
│   ├── __init__.py
│   └── main.py                         # Flask + PostgreSQL web app (/healthz, /api/info, /api/pizzas, /order)
├── .github/workflows/
│   └── docker-publish.yml              # CI workflow to build & push Docker image to GHCR
├── terraform/
│   ├── versions.tf                     # Terraform >= 1.5.0 & render-oss/render provider
│   ├── providers.tf                    # Render provider configuration
│   ├── variables.tf                    # Input variables (sensitive API key & owner ID)
│   ├── main.tf                         # render_postgres + render_web_service (GHCR image)
│   ├── outputs.tf                      # Service URL, IDs, internal DB connection string
│   └── terraform.tfvars.example        # Template for terraform.tfvars (never commit real .tfvars)
├── k8s/
│   ├── 00-namespace.yaml               # pizzawsb namespace
│   ├── 01-postgres-secret.yaml         # PostgreSQL credentials & DATABASE_URL
│   ├── 02-postgres-deployment.yaml     # PostgreSQL 16 Deployment with health probes
│   ├── 03-postgres-service.yaml        # Internal ClusterIP Service (port 5432)
│   ├── 04-pizzawsb-configmap.yaml      # APP_VERSION, BANNER_MESSAGE, PORT
│   ├── 05-pizzawsb-deployment.yaml     # PizzaWSB Deployment (RollingUpdate, probes, anti-affinity)
│   └── 06-pizzawsb-service.yaml        # NodePort Service (port 80 -> 8000, nodePort 30080)
├── scripts/
│   └── run-k8s-experiments.sh          # Automated Killercoda / Linux K8s experiment runner
├── Dockerfile                          # Production container image (Python 3.12 + Gunicorn)
├── docker-compose.yml                  # Local Docker Compose test stack
├── requirements.txt
└── README.md
```

---

## Part 1: Terraform & Render (Infrastructure as Code)

### 1. Publish Image to GHCR
Push this repository to GitHub (GitHub Actions builds and publishes `ghcr.io/<your-github-username>/pizzawsb:latest`), or push manually:

```bash
docker build -t ghcr.io/<your-github-username>/pizzawsb:latest .
echo "<GITHUB_PAT>" | docker login ghcr.io -u <your-github-username> --password-stdin
docker push ghcr.io/<your-github-username>/pizzawsb:latest
```

Make sure the GHCR package visibility is set to **Public** (or configure a Render registry credential).

### 2. Configure Secure Variables
```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your render_api_key, render_owner_id, and ghcr_image_url
```

### 3. Execute Terraform Lifecycle
```bash
terraform init
terraform validate
terraform plan -out=tfplan
terraform apply tfplan
```

### 4. Perform an In-Place Update
Update `app_version` and `banner_message` (or pass `-var`) and apply again:
```bash
terraform plan -var="app_version=1.1.0" -var="banner_message=PizzaWSB Updated In-Place via Terraform!"
terraform apply -var="app_version=1.1.0" -var="banner_message=PizzaWSB Updated In-Place via Terraform!"
```

### 5. Clean Up Resources
```bash
terraform destroy
```

---

## Part 2: Kubernetes Lab (Killercoda Multi-Node & Local)

### 1. Deploy Manifests
If deploying from GHCR on Killercoda, update `image:` in `k8s/05-pizzawsb-deployment.yaml` to `ghcr.io/<your-github-username>/pizzawsb:latest` (or run `kubectl set image` after apply):

```bash
kubectl apply -f k8s/
kubectl rollout status deployment/postgres -n pizzawsb
kubectl rollout status deployment/pizzawsb-web -n pizzawsb
kubectl get pods,svc,endpoints -n pizzawsb -o wide
```

### 2. Core Advantages Experiments

**Experiment 1 — Self-Healing:**
```bash
POD=$(kubectl get pods -n pizzawsb -l app=pizzawsb-web -o jsonpath='{.items[0].metadata.name}')
kubectl delete pod "$POD" -n pizzawsb
kubectl get pods -n pizzawsb -o wide
kubectl get events -n pizzawsb --sort-by='.lastTimestamp'
```

**Experiment 2 — Horizontal Scaling & Load Balancing:**
```bash
kubectl scale deployment/pizzawsb-web -n pizzawsb --replicas=4
kubectl rollout status deployment/pizzawsb-web -n pizzawsb
kubectl get endpoints pizzawsb-service -n pizzawsb
kubectl run curl-lb --rm -i --restart=Never -n pizzawsb --image=curlimages/curl:8.10.1 -- \
  sh -c 'for i in $(seq 1 12); do curl -s http://pizzawsb-service/api/info; echo ""; done'
```

**Experiment 3 — Zero-Downtime Rolling Update:**
```bash
kubectl set env deployment/pizzawsb-web -n pizzawsb \
  APP_VERSION=2.0.0 \
  BANNER_MESSAGE="PizzaWSB v2.0 — Zero-Downtime Rolling Update!"
kubectl rollout status deployment/pizzawsb-web -n pizzawsb
kubectl rollout history deployment/pizzawsb-web -n pizzawsb
kubectl run curl-v2 --rm -i --restart=Never -n pizzawsb --image=curlimages/curl:8.10.1 -- \
  sh -c 'for i in $(seq 1 6); do curl -s http://pizzawsb-service/api/info; echo ""; done'
```

Or run all three experiments automatically:
```bash
chmod +x scripts/run-k8s-experiments.sh
./scripts/run-k8s-experiments.sh
```
