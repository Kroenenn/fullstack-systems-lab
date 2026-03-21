from django.urls import path
from strawberry.django.views import AsyncGraphQLView

from apps.transit.dataloaders import make_loaders
from apps.transit.schema import schema


class TransitGraphQLView(AsyncGraphQLView):
    """GraphQL view con DataLoaders inyectados en el contexto por request."""

    async def get_context(self, request, response):
        return {
            "request": request,
            "loaders": make_loaders(),
        }


urlpatterns = [
    path("graphql/", TransitGraphQLView.as_view(schema=schema)),
]
