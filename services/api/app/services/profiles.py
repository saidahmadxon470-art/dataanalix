"""The signed-in user's own profile. There is deliberately no way to name another user."""

from app.db import crud
from app.db.database import Row, Session
from app.models import Principal
from app.schemas.profile import ProfileUpdate

TABLE = "profiles"


def _shown(row: Row, principal: Principal) -> Row:
    return row | {
        "email": principal.email,
        "has_avatar": row["avatar_updated_at"] is not None,
        "avatar_version": row["avatar_updated_at"],
    }


def get(db: Session, principal: Principal) -> Row:
    return _shown(crud.get(db, TABLE, principal.user_id), principal)


def update(db: Session, principal: Principal, data: ProfileUpdate) -> Row:
    row = crud.update(db, TABLE, principal.user_id, data.model_dump(exclude_unset=True))
    return _shown(row, principal)
