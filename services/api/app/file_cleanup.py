"""Removes the files of deleted datasets after the response, once the deletion is committed."""

from typing import Annotated

from fastapi import BackgroundTasks, Depends, Request

from app.dependencies import AccessToken, get_principal
from app.models import Principal
from app.preview.service import file_id
from app.uploads.service import remove_deleted_files


def clean_up_files(
    request: Request,
    background: BackgroundTasks,
    principal: Annotated[Principal, Depends(get_principal)],
    token: AccessToken,
) -> None:
    state = request.app.state
    if state.storage is not None and state.database is not None:
        background.add_task(
            remove_deleted_files,
            state.database,
            principal,
            token,
            state.storage,
            lambda path: state.previews.discard(file_id(path)),
        )


CleansUpFiles = Depends(clean_up_files)
