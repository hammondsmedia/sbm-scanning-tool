from pydantic import BaseModel
from typing import Optional


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: str

    model_config = {"from_attributes": True}
