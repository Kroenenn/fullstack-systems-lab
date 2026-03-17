"""URLs de la app routes — generadas automáticamente por el Router de DRF."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter

from .views import RouteViewSet, StopViewSet

router = DefaultRouter()
router.register(r"stops", StopViewSet, basename="stop")
router.register(r"routes", RouteViewSet, basename="route")

urlpatterns = router.urls
