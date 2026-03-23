from rest_framework import viewsets

from .models import Route
from .serializers import RouteSerializer


class RouteViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Route.objects.all()
    serializer_class = RouteSerializer
