from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel


router = APIRouter()


class HealthOut(BaseModel):
    status: Literal["ok"]


@router.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    """
    INTERFACE_CONTRACT.md:
    - GET /health -> { "status": "ok" }
    """
    return HealthOut(status="ok")
