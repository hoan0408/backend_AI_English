from pydantic import BaseModel
from typing import List, Optional

class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str = "1.0.0"

class DatabaseStatusResponse(BaseModel):
    status: str
    database: str
    mysql_version: Optional[str] = None
    tables: List[str]
    message: str

