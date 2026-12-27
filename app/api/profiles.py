"""/profiles: resume upload -> CandidateProfile, removal-only review, list, delete (addendum E1 §1.6).

The uploaded file and the extracted text live only in memory for the duration of the request;
only the grounded profile and a hash of the text are stored (R8).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import Field, ValidationError
from starlette.datastructures import UploadFile

from app.api.deps import (
    PROFILE_LIMIT,
    Container,
    get_container,
    get_current_user,
    limiter,
    parse_uuid,
)
from app.core.config import settings
from app.core.errors import AppValidationError, PayloadTooLargeError
from app.db.models import CandidateProfileRecord, User
from app.evaluation.schemas import CandidateProfile, StrictModel
from app.profiles.extract import check_readable, extract_resume_text, normalise_text

router = APIRouter(prefix="/profiles", tags=["profiles"])


class ProfileTextIn(StrictModel):
    text: str = Field(min_length=1, max_length=100_000)
    label: str | None = Field(default=None, max_length=80)


class ProfileUpdateIn(StrictModel):
    profile: CandidateProfile
    label: str | None = Field(default=None, max_length=80)


class ProfileOut(StrictModel):
    id: str
    label: str
    profile: CandidateProfile
    ungrounded_item_count: int
    created_at: str


class ProfileList(StrictModel):
    items: list[ProfileOut]


def profile_out(record: CandidateProfileRecord) -> ProfileOut:
    return ProfileOut(
        id=str(record.id),
        label=record.label,
        profile=CandidateProfile.model_validate(record.profile),
        ungrounded_item_count=record.ungrounded_item_count,
        created_at=record.created_at.isoformat(),
    )


async def _resume_from_request(request: Request) -> tuple[str, str | None]:
    ctype = request.headers.get("content-type", "")
    if ctype.startswith("multipart/form-data"):
        declared = request.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > settings.MAX_RESUME_BYTES + 64_000:
            raise PayloadTooLargeError("Resume files must be 2 MB or smaller")
        form = await request.form()
        upload = form.get("file")
        if not isinstance(upload, UploadFile):
            raise AppValidationError("Attach the resume as a 'file' field", {"field": "file"})
        data = await upload.read(settings.MAX_RESUME_BYTES + 1)
        text = await extract_resume_text(data, upload.filename, upload.content_type)
        del data
        label = form.get("label")
        return text, label if isinstance(label, str) else None
    try:
        body = ProfileTextIn.model_validate(await request.json())
    except (ValidationError, ValueError) as exc:
        raise AppValidationError("Send a resume file or {'text': '...'}") from exc
    return check_readable(normalise_text(body.text)), body.label


@router.post("", response_model=ProfileOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(PROFILE_LIMIT)
async def create_profile(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> ProfileOut:
    text, label = await _resume_from_request(request)
    draft = await container.profiles.analyse(user.id, text, label)
    del text
    if not draft.created:  # same resume uploaded before: the saved (possibly edited) profile
        response.status_code = status.HTTP_200_OK
    return profile_out(draft.record)


@router.get("", response_model=ProfileList)
async def list_profiles(
    user: User = Depends(get_current_user), container: Container = Depends(get_container)
) -> ProfileList:
    return ProfileList(items=[profile_out(r) for r in await container.profiles.list(user.id)])


@router.get("/{profile_id}", response_model=ProfileOut)
async def get_profile(
    profile_id: str,
    user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> ProfileOut:
    return profile_out(await container.profiles.get(user.id, parse_uuid(profile_id, "Profile")))


@router.put("/{profile_id}", response_model=ProfileOut)
async def update_profile(
    profile_id: str,
    body: ProfileUpdateIn,
    user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> ProfileOut:
    record = await container.profiles.update(
        user.id, parse_uuid(profile_id, "Profile"), body.profile, body.label
    )
    return profile_out(record)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(
    profile_id: str,
    user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> Response:
    await container.profiles.delete(user.id, parse_uuid(profile_id, "Profile"))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
