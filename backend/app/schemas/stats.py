from datetime import datetime

from pydantic import BaseModel, Field


class AdminStats(BaseModel):
    generated_at: datetime
    users: dict = Field(description="total, by_role, inactive, new_last_7_days")
    rescuers: dict = Field(description="by_approval, available_now")
    emergencies: dict = Field(description="total, open, needs_admin (UNDER_REVIEW), by_status, last_24_hours, last_7_days")
    lost_found: dict = Field(description="active_lost, active_found, reunited, resolved, matches_suggested")
