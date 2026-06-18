from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.cloud_credential import CloudCredential, ProviderEnum
from app.schemas.credential import CredentialCreate, CredentialUpdate, CredentialResponse
from app.api.deps import get_current_user, get_current_superuser
from app.models.user import User
from app.core.security import encrypt_credential, decrypt_credential
from app.providers.registry import ProviderRegistry
import json

router = APIRouter(prefix="/credentials", tags=["credentials"])


@router.get("")
async def list_credentials(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(CloudCredential).order_by(CloudCredential.name))
    creds = result.scalars().all()
    return [
        {
            "id": str(c.id),
            "name": c.name,
            "provider": c.provider.value,
            "account_id": c.account_id,
            "account_alias": c.account_alias,
            "is_active": c.is_active,
            "last_validated": c.last_validated.isoformat() if c.last_validated else None,
            "last_sync": c.last_sync.isoformat() if c.last_sync else None,
            "sync_error": c.sync_error,
        }
        for c in creds
    ]


@router.post("", status_code=201)
async def create_credential(
    body: CredentialCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_superuser),
):
    encrypted = encrypt_credential(json.dumps(body.credentials))
    cred = CloudCredential(
        name=body.name,
        provider=ProviderEnum(body.provider),
        account_id=body.account_id,
        account_alias=body.account_alias,
        encrypted_credentials=encrypted,
        assume_role_arn=body.assume_role_arn,
        external_id=body.external_id,
        created_by=current_user.email,
    )
    db.add(cred)
    await db.flush()
    return {"id": str(cred.id), "message": "Credential created"}


@router.post("/{credential_id}/validate")
async def validate_credential(
    credential_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(CloudCredential).where(CloudCredential.id == credential_id))
    cred = result.scalar_one_or_none()
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found")

    credentials = json.loads(decrypt_credential(cred.encrypted_credentials))
    provider = ProviderRegistry.get_provider(cred.provider.value, credentials)
    is_valid = await provider.validate_credentials()

    from datetime import datetime
    cred.last_validated = datetime.utcnow()

    return {"valid": is_valid, "provider": cred.provider.value}


@router.delete("/{credential_id}", status_code=204)
async def delete_credential(
    credential_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_superuser),
):
    result = await db.execute(select(CloudCredential).where(CloudCredential.id == credential_id))
    cred = result.scalar_one_or_none()
    if not cred:
        raise HTTPException(status_code=404, detail="Credential not found")
    await db.delete(cred)
