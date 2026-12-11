from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.document import DocumentType
from app.schemas.common import UTCDateTime


class CreateDocumentSchema(BaseModel):
    # Optional so both the unit-test form (with application_id) and the REST body
    # (application_id taken from the URL path) validate.
    application_id: Optional[int] = None
    doc_type: DocumentType
    file_name: str = Field(..., min_length=1, max_length=255)


DocumentCreate = CreateDocumentSchema


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    application_id: int
    doc_type: DocumentType
    file_name: str
    uploaded_at: Optional[UTCDateTime] = None
    verified: bool
