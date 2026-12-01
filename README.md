# Lab 8: Application Observability with Prometheus, Alertmanager & Grafana

This stack sets up end-to-end monitoring, alerting, and visualization for an instrumented FastAPI application using Docker Compose.

## Architecture

| Service | Port | Purpose |
| :--- | :--- | :--- |
| **sample-app** (`app/main.py`) | `8000` | FastAPI service instrumented with `prometheus_client` (`/metrics`) |
| **Prometheus** (`prometheus/`) | `9090` | Scrapes metrics and evaluates alerting rules |
| **Alertmanager** (`alertmanager/`) | `9093` | Deduplicates, groups, inhibits, and routes firing alerts |
| **alert-receiver** (`alert-receiver/`) | `5001` | Local mock webhook receiver logging alerts & exposing `GET /alerts` |
| **Grafana** (`grafana/`) | `3000` | Auto-provisioned datasources and *Lab8 Application Observability* dashboard |

## Quick Start

```powershell
docker-compose up -d --build
```

Open the UIs:
- **Grafana**: http://localhost:3000 (`admin` / `admin`) — home dashboard loads automatically
- **Prometheus**: http://localhost:9090 (Targets: `/targets`, Alerts: `/alerts`)
- **Alertmanager**: http://localhost:9093
- **Sample App**: http://localhost:8000 (Metrics: http://localhost:8000/metrics)
- **Mock Webhook Receiver**: http://localhost:5001/alerts

## Configured Alert Rules (`prometheus/alert_rules.yml`)

| Alert | Severity | Condition | `for` |
| :--- | :--- | :--- | :--- |
| `InstanceDown` | `critical` | `up == 0` | `30s` |
| `AppHealthDegraded` | `critical` | `app_health_status == 0` | `30s` |
| `HighErrorRate` | `critical` | 5xx rate > 5% over 2m | `1m` |
| `HighRequestLatencyP95` | `warning` | P95 latency > 0.5s over 2m | `1m` |
| `HighQueueDepth` | `warning` | `app_queue_depth > 50` | `1m` |

## Testing & Verification

1. **Generate normal traffic** (populates Grafana charts):
   ```powershell
   python scripts/simulate_traffic.py --mode normal --duration 60
   ```
2. **Trigger `HighErrorRate` alert**:
   ```powershell
   python scripts/simulate_traffic.py --mode errors --duration 90
   ```
3. **Trigger `HighRequestLatencyP95` alert**:
   ```powershell
   python scripts/simulate_traffic.py --mode slow --duration 90
   ```
4. **Trigger `AppHealthDegraded` and `HighQueueDepth` alerts**:
   ```powershell
   Invoke-RestMethod -Method Post http://localhost:8000/degrade
   # To recover:
   Invoke-RestMethod -Method Post http://localhost:8000/recover
   ```
5. **Inspect delivered webhook notifications**:
   ```powershell
   Invoke-RestMethod http://localhost:5001/alerts
   # or view container logs:
   docker-compose logs -f alert-receiver
   ```

## Tear Down

```powershell
docker-compose down -v
```
