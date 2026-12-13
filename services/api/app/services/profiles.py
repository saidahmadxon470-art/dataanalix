"""The signed-in user's own profile. There is deliberately no way to name another user."""

from app.db import crud
from app.db.database import Row, Session
from app.models import Principal
from app.schemas.profile import ProfileUpdate

TABLE = "profiles"


def get(db: Session, principal: Principal) -> Row:
    return crud.get(db, TABLE, principal.user_id) | {"email": principal.email}


def update(db: Session, principal: Principal, data: ProfileUpdate) -> Row:
    row = crud.update(db, TABLE, principal.user_id, data.model_dump(exclude_unset=True))
    return row | {"email": principal.email}
