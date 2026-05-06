from pydantic import BaseModel


class ImageUploadResponse(BaseModel):
    url:str
    path:str
    filename:str
    size:int
