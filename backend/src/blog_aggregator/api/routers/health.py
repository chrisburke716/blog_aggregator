from fastapi import APIRouter, Response, status

from blog_aggregator.api.deps import HealthServiceDep
from blog_aggregator.api.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={503: {"model": HealthResponse, "description": "Unhealthy"}},
)
def health(service: HealthServiceDep, response: Response) -> HealthResponse:
    result = service.check()
    if not result.ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse.model_validate(result)
