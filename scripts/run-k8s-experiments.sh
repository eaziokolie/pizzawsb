#!/usr/bin/env bash
set -euo pipefail

NS="pizzawsb"
echo "=== 0. Cluster Nodes ==="
kubectl get nodes -o wide

echo "=== 1. Deploying PizzaWSB & PostgreSQL Manifests ==="
kubectl apply -f k8s/
kubectl rollout status deployment/postgres -n "$NS" --timeout=120s
kubectl rollout status deployment/pizzawsb-web -n "$NS" --timeout=120s
kubectl get pods -n "$NS" -o wide
kubectl get svc,endpoints -n "$NS"

echo ""
echo "=== 2. Experiment A: Self-Healing ==="
VICTIM_POD=$(kubectl get pods -n "$NS" -l app=pizzawsb-web -o jsonpath='{.items[0].metadata.name}')
echo "Deleting pod: $VICTIM_POD"
kubectl delete pod "$VICTIM_POD" -n "$NS" --wait=false
sleep 5
kubectl wait --for=condition=Ready pod -l app=pizzawsb-web -n "$NS" --timeout=90s
kubectl get pods -n "$NS" -o wide
kubectl get events -n "$NS" --sort-by='.lastTimestamp' | tail -n 15

echo ""
echo "=== 3. Experiment B: Horizontal Scaling & Load Balancing ==="
kubectl scale deployment/pizzawsb-web -n "$NS" --replicas=4
kubectl rollout status deployment/pizzawsb-web -n "$NS" --timeout=120s
kubectl get pods -n "$NS" -o wide
kubectl get endpoints pizzawsb-service -n "$NS"
echo "Sending 12 requests to pizzawsb-service to verify load-balancing:"
kubectl run curl-test --rm -i --restart=Never -n "$NS" --image=curlimages/curl:8.10.1 -- \
  sh -c 'for i in $(seq 1 12); do curl -s http://pizzawsb-service/api/info; echo ""; done'

echo ""
echo "=== 4. Experiment C: Zero-Downtime Rolling Update ==="
kubectl set env deployment/pizzawsb-web -n "$NS" \
  APP_VERSION=2.0.0 \
  BANNER_MESSAGE="PizzaWSB v2.0 — Zero-Downtime Rolling Update!"
kubectl rollout status deployment/pizzawsb-web -n "$NS" --timeout=120s
kubectl rollout history deployment/pizzawsb-web -n "$NS"
kubectl run curl-verify --rm -i --restart=Never -n "$NS" --image=curlimages/curl:8.10.1 -- \
  sh -c 'for i in $(seq 1 6); do curl -s http://pizzawsb-service/api/info; echo ""; done'
