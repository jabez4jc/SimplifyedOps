from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime


class CredentialCreate(BaseModel):
    name: str
    provider: str
    account_id: Optional[str] = None
    account_alias: Optional[str] = None
    credentials: Dict[str, Any]   # plain-text; encrypted before storage
    assume_role_arn: Optional[str] = None
    external_id: Optional[str] = None


class CredentialUpdate(BaseModel):
    name: Optional[str] = None
    account_alias: Optional[str] = None
    credentials: Optional[Dict[str, Any]] = None
    assume_role_arn: Optional[str] = None
    is_active: Optional[bool] = None


class CredentialResponse(BaseModel):
    id: str
    name: str
    provider: str
    account_id: Optional[str]
    account_alias: Optional[str]
    is_active: bool
    last_validated: Optional[datetime]
    last_sync: Optional[datetime]
    sync_error: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
