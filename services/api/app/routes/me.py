from typing import Annotated

from fastapi import APIRouter, Depends

from app.dependencies import DbSession, get_principal
from app.models import Principal
from app.schemas.profile import Profile, ProfileUpdate
from app.services import profiles as service

router = APIRouter(prefix="/me", tags=["profile"])

CurrentUser = Annotated[Principal, Depends(get_principal)]


@router.get("", response_model=Profile, operation_id="getMyProfile")
def get_my_profile(user: CurrentUser, db: DbSession):
    return service.get(db, user)


@router.patch("", response_model=Profile, operation_id="updateMyProfile")
def update_my_profile(data: ProfileUpdate, user: CurrentUser, db: DbSession):
    return service.update(db, user, data)
