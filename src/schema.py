from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    client_id: Optional[str] = Field(
        default=None,
        description="Optional client id like CLT-001"
    )


class ChatResponse(BaseModel):
    response: str
    route: str
    client_id: Optional[str]
    retrieved_context: List[str]
    database_context: Dict[str, Any]


class IngestResponse(BaseModel):
    status: str
    message: str
    pdf_files_found: int
    chunks_added: int
    collection_count: int
