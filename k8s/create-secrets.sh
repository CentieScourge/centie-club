#!/bin/sh
# Creates the namespaces and the secrets with random values.
# Safe to run many times: an existing secret is never changed
# (changing DB_PASSWORD after the database was created would break the login).
set -e

kubectl get namespace cityhall   >/dev/null 2>&1 || kubectl create namespace cityhall
kubectl get namespace monitoring >/dev/null 2>&1 || kubectl create namespace monitoring

rand() { head -c 48 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c "$1"; }

if kubectl -n cityhall get secret cityhall-secrets >/dev/null 2>&1; then
  echo "secret cityhall/cityhall-secrets already exists - left unchanged"
else
  kubectl -n cityhall create secret generic cityhall-secrets \
    --from-literal=SECRET_KEY="$(rand 50)" \
    --from-literal=DB_PASSWORD="$(rand 24)"
fi

if kubectl -n monitoring get secret grafana-admin >/dev/null 2>&1; then
  echo "secret monitoring/grafana-admin already exists - left unchanged"
else
  kubectl -n monitoring create secret generic grafana-admin \
    --from-literal=password="$(rand 16)"
fi

echo
echo "Grafana login: admin"
echo "Grafana password:"
echo "  kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.password}' | base64 -d; echo"
