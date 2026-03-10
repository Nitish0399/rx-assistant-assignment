from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..db import get_db
from ..models import User, Conversation, GmailCache, GCalCache, GDriveCache, SyncMetadata


router = APIRouter(tags=["users"])


class CreateUserRequest(BaseModel):
    name: str


class CreateUserResponse(BaseModel):
    id: UUID
    name: str


@router.post("/users", response_model=CreateUserResponse)
def create_user(payload: CreateUserRequest, db=Depends(get_db)):
    """
    Create a new user row identified by a display name.
    If a user with the same name already exists, return that user.
    """
    existing = db.query(User).filter(User.email == payload.name).one_or_none()
    if existing:
        return CreateUserResponse(id=existing.id, name=existing.email)

    user = User(email=payload.name)
    db.add(user)
    db.commit()
    db.refresh(user)
    return CreateUserResponse(id=user.id, name=user.email)


@router.post("/admin/clear")
def clear_all_data(db=Depends(get_db)):
    """
    Danger: debugging convenience endpoint that clears all multi-tenant data.
    Not for production use.
    """
    db.query(Conversation).delete()
    db.query(GmailCache).delete()
    db.query(GCalCache).delete()
    db.query(GDriveCache).delete()
    db.query(SyncMetadata).delete()
    db.query(User).delete()
    db.commit()
    return {"status": "cleared"}

