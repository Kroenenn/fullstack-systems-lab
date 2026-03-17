"""Tests de endpoints REST con APIClient de DRF."""

from __future__ import annotations

import pytest
from rest_framework import status
from rest_framework.test import APIClient

from apps.routes.models import Stop

from .factories import RouteFactory, StopFactory, StopFarFactory


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def admin_client(db) -> APIClient:
    from django.contrib.auth import get_user_model

    User = get_user_model()
    user = User.objects.create_user(
        username="admin_test", password="pass", is_staff=True
    )
    client = APIClient()
    client.force_authenticate(user=user)
    return client


@pytest.mark.django_db
class TestStopList:
    def test_list_returns_200(self, api_client: APIClient) -> None:
        response = api_client.get("/api/stops/")
        assert response.status_code == status.HTTP_200_OK

    def test_list_returns_all_stops(self, api_client: APIClient) -> None:
        StopFactory.create_batch(3)
        response = api_client.get("/api/stops/")
        assert response.data["count"] == 3

    def test_list_filters_by_zone(self, api_client: APIClient) -> None:
        StopFactory(zone="centro")
        StopFactory(zone="norte")
        response = api_client.get("/api/stops/?zone=centro")
        assert response.data["count"] == 1

    def test_list_filters_by_active(self, api_client: APIClient) -> None:
        StopFactory(is_active=True)
        StopFactory(is_active=False)
        response = api_client.get("/api/stops/?is_active=true")
        assert response.data["count"] == 1


@pytest.mark.django_db
class TestStopCreate:
    def test_create_requires_auth(self, api_client: APIClient) -> None:
        payload = {
            "code": "NEW01",
            "name": "Parada nueva",
            "location": {"lat": 9.9347, "lon": -84.0875},
            "zone": "centro",
        }
        response = api_client.post("/api/stops/", payload, format="json")
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_create_by_admin(self, admin_client: APIClient) -> None:
        payload = {
            "code": "NEW01",
            "name": "Parada nueva",
            "location": {"lat": 9.9347, "lon": -84.0875},
            "zone": "centro",
        }
        response = admin_client.post("/api/stops/", payload, format="json")
        assert response.status_code == status.HTTP_201_CREATED
        assert Stop.objects.filter(code="NEW01").exists()

    def test_create_validates_lat_range(self, admin_client: APIClient) -> None:
        payload = {
            "code": "BAD01",
            "name": "Parada inválida",
            "location": {"lat": 999, "lon": -84.0875},
            "zone": "centro",
        }
        response = admin_client.post("/api/stops/", payload, format="json")
        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestStopRetrieve:
    def test_retrieve_returns_correct_stop(self,
                                           api_client: APIClient) -> None:
        stop = StopFactory(code="STP_GET")
        response = api_client.get(f"/api/stops/{stop.id}/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["code"] == "STP_GET"

    def test_retrieve_location_has_lat_lon(self,
                                           api_client: APIClient) -> None:
        stop = StopFactory()
        response = api_client.get(f"/api/stops/{stop.id}/")
        assert "lat" in response.data["location"]
        assert "lon" in response.data["location"]


@pytest.mark.django_db
class TestStopNearby:
    def test_nearby_requires_lat_lon(self, api_client: APIClient) -> None:
        response = api_client.get("/api/stops/nearby/")
        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_nearby_returns_close_stops(self, api_client: APIClient) -> None:
        close = StopFactory()
        StopFarFactory()
        response = api_client.get(
            "/api/stops/nearby/?lat=9.9347&lon=-84.0875&radius=500"
        )
        assert response.status_code == status.HTTP_200_OK
        codes = [s["code"] for s in response.data["results"]]
        assert close.code in codes

    def test_nearby_includes_distance_m(self, api_client: APIClient) -> None:
        StopFactory()
        response = api_client.get(
            "/api/stops/nearby/?lat=9.9347&lon=-84.0875&radius=500"
        )
        assert "distance_m" in response.data["results"][0]


@pytest.mark.django_db
class TestRouteList:
    def test_list_returns_200(self, api_client: APIClient) -> None:
        response = api_client.get("/api/routes/")
        assert response.status_code == status.HTTP_200_OK

    def test_route_includes_stops(self, api_client: APIClient) -> None:
        stop = StopFactory()
        route = RouteFactory()
        route.stops.add(stop)
        response = api_client.get(f"/api/routes/{route.id}/")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["stops"]) == 1
