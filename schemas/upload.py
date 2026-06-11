from pydantic import BaseModel, ConfigDict, Field


class ImageUploadResponse(BaseModel):
    url:str
    path:str
    filename:str
    size:int
    mime_type: str | None = Field(default=None, alias="mimeType")

    model_config = ConfigDict(populate_by_name=True)


class DocumentUploadResponse(BaseModel):
    url: str
    path: str
    filename: str
    size: int
    mime_type: str = Field(..., alias="mimeType")

    model_config = ConfigDict(populate_by_name=True)
