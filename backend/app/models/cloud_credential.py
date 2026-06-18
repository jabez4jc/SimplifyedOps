from sqlalchemy import Column, String, Boolean, DateTime, Text, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.core.database import Base
import uuid
import enum
from datetime import datetime


class ProviderEnum(str, enum.Enum):
    AWS_EC2 = "aws_ec2"
    AWS_LIGHTSAIL = "aws_lightsail"
    GCP = "gcp"
    AZURE = "azure"
    LINODE = "linode"


class CloudCredential(Base):
    __tablename__ = "cloud_credentials"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    provider = Column(SAEnum(ProviderEnum), nullable=False)
    account_id = Column(String(255))       # AWS account ID, GCP project, Azure subscription, etc.
    account_alias = Column(String(255))    # human-readable alias

    # Encrypted credential fields
    encrypted_credentials = Column(Text, nullable=False)  # Fernet-encrypted JSON

    is_active = Column(Boolean, default=True, nullable=False)
    last_validated = Column(DateTime(timezone=True))
    last_sync = Column(DateTime(timezone=True))
    sync_error = Column(Text)

    # Optional role/delegation info
    assume_role_arn = Column(String(512))
    external_id = Column(String(255))

    created_at = Column(DateTime(timezone=True), default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = Column(String(255))
