"""
Collects screenshots of the running stack inside the CI test cluster.

Used by the job "3. Deploy to test Kubernetes (kind)" in .github/workflows/ci.yml.
The step before starts kubectl port-forward for every service; this script opens
the pages in a headless browser and saves PNG files to ./evidence, which the
pipeline uploads as the artifact "evidence".

Every screenshot is independent: if one page fails, the others are still saved.
"""
import base64
import os
import sys
import time

from playwright.sync_api import sync_playwright

OUT = "evidence"
WEB = "http://localhost:18080"
PROM = "http://localhost:19090"
GRAFANA = "http://localhost:13000"
DASHBOARD = "https://localhost:18443"

GRAFANA_PASSWORD = os.environ.get("GRAFANA_PASSWORD", "")
DASHBOARD_TOKEN = os.environ.get("DASHBOARD_TOKEN", "")

failed = []


def shot(browser, name, url, headers=None, wait=4, width=1600, height=1000, full_page=True):
    """Open url in a fresh browser context and save evidence/<name>.png."""
    try:
        context = browser.new_context(
            viewport={"width": width, "height": height},
            ignore_https_errors=True,
            extra_http_headers=headers or {},
        )
        page = context.new_page()
        page.goto(url, wait_until="load", timeout=60000)
        try:
            page.wait_for_load_state("networkidle", timeout=20000)
        except Exception:
            pass  # pages with auto-refresh never become idle
        time.sleep(wait)
        page.screenshot(path=f"{OUT}/{name}.png", full_page=full_page)
        context.close()
        print(f"saved {name}.png  <- {url}")
    except Exception as exc:  # noqa: BLE001 - evidence must never break the pipeline
        failed.append(name)
        print(f"FAILED {name}: {exc}")


def main():
    os.makedirs(OUT, exist_ok=True)
    grafana_auth = {
        "Authorization": "Basic " + base64.b64encode(f"admin:{GRAFANA_PASSWORD}".encode()).decode()
    }
    dashboard_auth = {"Authorization": f"Bearer {DASHBOARD_TOKEN}"}

    with sync_playwright() as p:
        channel = os.environ.get("EVIDENCE_BROWSER_CHANNEL")  # e.g. "chrome" to use an installed browser
        browser = p.chromium.launch(channel=channel) if channel else p.chromium.launch()

        # the application itself
        shot(browser, "10-site-home", f"{WEB}/", wait=2)
        shot(browser, "11-site-laws", f"{WEB}/laws/", wait=2)

        # Prometheus
        shot(browser, "20-prometheus-targets", f"{PROM}/targets", wait=5)
        shot(browser, "21-prometheus-alerts", f"{PROM}/alerts", wait=5)
        shot(
            browser,
            "22-prometheus-query",
            f"{PROM}/graph?g0.expr=sum%20by%20(pod)%20(rate(django_http_requests_total_by_method_total%5B2m%5D))&g0.tab=0&g0.range_input=15m",
            wait=5,
        )

        # Grafana dashboard (kiosk mode hides the menus)
        shot(
            browser,
            "30-grafana-dashboard",
            f"{GRAFANA}/d/cityhall-overview/city-hall-portal-overview?orgId=1&from=now-15m&to=now&kiosk",
            headers=grafana_auth,
            wait=12,
            height=1500,
        )

        # Kubernetes dashboard
        for name, path in [
            ("40-k8s-dashboard-workloads", "/#/workloads?namespace=cityhall"),
            ("41-k8s-dashboard-pods", "/#/pod?namespace=cityhall"),
            ("42-k8s-dashboard-deployment", "/#/deployment/cityhall/cityhall-web?namespace=cityhall"),
        ]:
            shot(browser, name, f"{DASHBOARD}{path}", headers=dashboard_auth, wait=8)

        browser.close()

    if failed:
        print("Screenshots not taken:", ", ".join(failed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
