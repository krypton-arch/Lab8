"""Sample FastAPI application instrumented with Prometheus metrics."""

import random
import time
from typing import Callable

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

app = FastAPI(title="Lab8 Observable Service", version="1.0.0")

# --- Prometheus Metrics ---
HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total number of HTTP requests",
    ["method", "endpoint", "status"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

HTTP_REQUESTS_IN_PROGRESS = Gauge(
    "http_requests_in_progress",
    "Number of HTTP requests currently in progress",
    ["endpoint"],
)

APP_ORDERS_PROCESSED_TOTAL = Counter(
    "app_orders_processed_total",
    "Total number of simulated orders processed",
    ["status"],
)

APP_QUEUE_DEPTH = Gauge(
    "app_queue_depth",
    "Simulated background job queue depth",
)

APP_HEALTH_STATUS = Gauge(
    "app_health_status",
    "Application health state (1 = healthy, 0 = degraded)",
)
APP_HEALTH_STATUS.set(1)
_service_healthy = True


@app.middleware("http")
async def prometheus_middleware(request: Request, call_next: Callable) -> Response:
    """Record RED (Rate, Errors, Duration) metrics for every non-metrics endpoint."""
    endpoint = request.url.path
    if endpoint == "/metrics":
        return await call_next(request)

    method = request.method
    HTTP_REQUESTS_IN_PROGRESS.labels(endpoint=endpoint).inc()
    start_time = time.perf_counter()
    status_code = 500

    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        duration = time.perf_counter() - start_time
        HTTP_REQUEST_DURATION_SECONDS.labels(
            method=method, endpoint=endpoint
        ).observe(duration)
        HTTP_REQUESTS_TOTAL.labels(
            method=method, endpoint=endpoint, status=str(status_code)
        ).inc()
        HTTP_REQUESTS_IN_PROGRESS.labels(endpoint=endpoint).dec()


@app.get("/")
def read_root():
    """Return service overview and available test endpoints."""
    return {
        "service": "lab8-observable-app",
        "status": "running",
        "endpoints": [
            "/health",
            "/items",
            "/orders",
            "/slow",
            "/error",
            "/degrade",
            "/recover",
            "/metrics",
        ],
    }


@app.get("/health")
def health_check():
    """Return health check status; reflects degraded state if toggled."""
    if not _service_healthy:
        raise HTTPException(status_code=503, detail="Service is in degraded state")
    return {"status": "healthy"}


@app.get("/items")
def list_items():
    """Fast endpoint simulating a normal read workload."""
    time.sleep(random.uniform(0.01, 0.06))
    APP_QUEUE_DEPTH.set(random.randint(1, 15))
    return {
        "items": [
            {"id": 1, "name": "widget-alpha", "stock": 42},
            {"id": 2, "name": "widget-beta", "stock": 17},
        ]
    }


@app.post("/orders")
def create_order():
    """Simulate order processing with occasional validation failures."""
    time.sleep(random.uniform(0.03, 0.15))
    if random.random() < 0.1:
        APP_ORDERS_PROCESSED_TOTAL.labels(status="failed").inc()
        raise HTTPException(status_code=500, detail="Simulated order processing error")
    APP_ORDERS_PROCESSED_TOTAL.labels(status="success").inc()
    APP_QUEUE_DEPTH.set(random.randint(2, 25))
    return {"order_id": random.randint(1000, 9999), "status": "processed"}


@app.get("/slow")
def slow_endpoint(delay: float = 1.5):
    """Simulate high-latency responses to trigger latency alerts."""
    bounded_delay = max(0.1, min(delay, 10.0))
    time.sleep(bounded_delay)
    return {"status": "completed", "delay_seconds": bounded_delay}


@app.get("/error")
def error_endpoint():
    """Always return HTTP 500 to test error-rate alerts."""
    raise HTTPException(status_code=500, detail="Simulated internal server error")


@app.post("/degrade")
def degrade_service():
    """Mark service degraded and inflate simulated queue depth."""
    global _service_healthy
    _service_healthy = False
    APP_HEALTH_STATUS.set(0)
    APP_QUEUE_DEPTH.set(120)
    return {"status": "degraded"}


@app.post("/recover")
def recover_service():
    """Restore service health and reset queue depth."""
    global _service_healthy
    _service_healthy = True
    APP_HEALTH_STATUS.set(1)
    APP_QUEUE_DEPTH.set(5)
    return {"status": "healthy"}


@app.get("/metrics")
def metrics():
    """Expose Prometheus metrics in OpenMetrics/text exposition format."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
