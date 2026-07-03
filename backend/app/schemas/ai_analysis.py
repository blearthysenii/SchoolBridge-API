from datetime import datetime

from pydantic import BaseModel


class AiSessionAnalysisResponse(BaseModel):
    id: int
    session_id: int
    teacher_id: int
    analysis_text: str
    model_name: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
