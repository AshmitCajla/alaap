from dataclasses import dataclass

from fastapi import Header, HTTPException
from sqlalchemy import select

from .. import auth, db, models


@dataclass
class Owner:
    user_id: int
    business_id: int


def current_owner(authorization: str | None = Header(default=None)) -> Owner:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Not signed in")
    data = auth.read_token(authorization.split(" ", 1)[1])
    if not data:
        raise HTTPException(401, "Session expired; sign in again")
    if data.get("op") or "biz" not in data:
        raise HTTPException(401, "Not a shop login")
    owner = Owner(int(data["sub"]), int(data["biz"]))
    if owner.user_id and not _still_allowed(owner):  # removed staff / branch access lose access at once
        raise HTTPException(401, "Session expired; sign in again")
    return owner


def _still_allowed(owner: "Owner") -> bool:
    with db.session() as s:
        user = s.get(models.OwnerUser, owner.user_id)
        if not user:
            return False
        return user.business_id == owner.business_id or bool(s.scalar(select(models.Membership.id).where(
            models.Membership.user_id == user.id, models.Membership.business_id == owner.business_id)))


@dataclass
class OperatorUser:
    operator_id: int


def current_operator(authorization: str | None = Header(default=None)) -> OperatorUser:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Not signed in")
    data = auth.read_token(authorization.split(" ", 1)[1])
    if not data or not data.get("op"):
        raise HTTPException(401, "Alaap team login needed")
    return OperatorUser(int(data["sub"]))


def role_of(owner: Owner) -> str:
    """'owner' or 'staff' for this login in the shop it's working in (home shop or a branch it was added to)."""
    if owner.user_id == 0:  # Alaap team support login
        return "owner"
    with db.session() as s:
        user = s.get(models.OwnerUser, owner.user_id)
        if not user:
            raise HTTPException(401, "Sign in again")
        if user.business_id == owner.business_id:
            return user.role or "owner"
        m = s.scalar(select(models.Membership).where(models.Membership.user_id == user.id,
                                                     models.Membership.business_id == owner.business_id))
        if not m:
            raise HTTPException(401, "Sign in again")
        return m.role


def owner_only(authorization: str | None = Header(default=None)) -> Owner:
    """Settings, billing, team and data deletion are for the shop's owner, not staff logins."""
    o = current_owner(authorization)
    if role_of(o) != "owner":
        raise HTTPException(403, "Only the shop owner can do this.")
    return o
