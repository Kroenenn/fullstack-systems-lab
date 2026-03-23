"""Middleware con métricas custom para endpoints de transporte."""

import time

from prometheus_client import Histogram

TRANSIT_REQUEST_DURATION = Histogram(
    "transit_request_duration_seconds",
    "Latencia de peticiones a endpoints de transporte",
    ["method", "endpoint"],
)


class TransitMetricsMiddleware:
    """Registra latencia de peticiones a rutas /api/routes/ y /api/stops/."""

    TRACKED_PREFIXES = ("/api/routes", "/api/stops")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        if not any(path.startswith(p) for p in self.TRACKED_PREFIXES):
            return self.get_response(request)

        endpoint = self._normalize(path)
        start = time.perf_counter()
        response = self.get_response(request)
        duration = time.perf_counter() - start

        TRANSIT_REQUEST_DURATION.labels(
            method=request.method,
            endpoint=endpoint,
        ).observe(duration)

        return response

    @staticmethod
    def _normalize(path: str) -> str:
        parts = path.strip("/").split("/")
        normalized = ["<id>" if part.isdigit() else part for part in parts]
        return "/" + "/".join(normalized)
