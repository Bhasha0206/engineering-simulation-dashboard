from pydantic import BaseModel, Field
from typing import Literal

class DemandCreate(BaseModel):
    component_id: int
    description: str = Field(min_length=3, max_length=4000)
    status: Literal["Open", "In Progress", "Resolved"] = "Open"
    origin_result_id: int | None = None

class DemandUpdate(BaseModel):
    description: str | None = Field(default=None, min_length=3, max_length=4000)
    status: Literal["Open", "In Progress", "Resolved"] | None = None

class DemandOut(BaseModel):
    id: int
    project: str
    component: str
    component_id: int
    description: str
    status: str
    origin_type: str
    origin_revision: str | None
    origin_result_id: int | None
    origin_metric: str | None
    origin_value_mm: float | None
    origin_frequency_hz: float | None
    origin_limit_mm: float | None
    revision_history: list[dict]
    latest_revision: str | None
    latest_status: str | None
    latest_peak_mm: float | None
    latest_peak_frequency_hz: float | None
    created_at: str
    updated_at: str
