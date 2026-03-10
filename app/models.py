import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Column,
    String,
    Text,
    DateTime,
    ForeignKey,
    JSON,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID

from .db import Base


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), nullable=False, unique=True)
    google_access_token = Column(Text, nullable=True)
    google_refresh_token = Column(Text, nullable=True)


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    query = Column(Text, nullable=False)
    intent = Column(JSON, nullable=True)
    response = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class GmailCache(Base):
    __tablename__ = "gmail_cache"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    email_id = Column(String(255), nullable=False)
    subject = Column(Text, nullable=True)
    body_preview = Column(Text, nullable=True)
    embedding = Column(Vector(1536))
    received_at = Column(DateTime, nullable=True)

    __table_args__ = (UniqueConstraint("user_id", "email_id", name="uq_gmail_user_email"),)


class GCalCache(Base):
    __tablename__ = "gcal_cache"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    event_id = Column(String(255), nullable=False)
    title = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    start_time = Column(DateTime, nullable=True)
    end_time = Column(DateTime, nullable=True)
    embedding = Column(Vector(1536))

    __table_args__ = (UniqueConstraint("user_id", "event_id", name="uq_gcal_user_event"),)


class GDriveCache(Base):
    __tablename__ = "gdrive_cache"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    file_id = Column(String(255), nullable=False)
    name = Column(Text, nullable=True)
    mime_type = Column(String(255), nullable=True)
    modified_at = Column(DateTime, nullable=True)
    embedding = Column(Vector(1536))

    __table_args__ = (UniqueConstraint("user_id", "file_id", name="uq_gdrive_user_file"),)


class SyncMetadata(Base):
    __tablename__ = "sync_metadata"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    service = Column(String(32), nullable=False)  # gmail, gcal, gdrive
    last_synced_at = Column(DateTime, nullable=True)

