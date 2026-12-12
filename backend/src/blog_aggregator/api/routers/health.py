from fastapi import APIRouter

from blog_aggregator.api.deps import HealthServiceDep
from blog_aggregator.api.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(service: HealthServiceDep) -> HealthResponse:
    return HealthResponse.model_validate(service.check())
