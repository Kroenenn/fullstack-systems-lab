"""URLs REST para la app tracking."""

from rest_framework.routers import DefaultRouter

from .views import VehiclePositionViewSet

router = DefaultRouter()
router.register(r"positions", VehiclePositionViewSet,
                basename="vehicle-position")

urlpatterns = router.urls
