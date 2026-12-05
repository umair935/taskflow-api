from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from ..deps import DB, CurrentUser, MemberProject, require_owner
from ..models import Membership, Project, User
from ..schemas import MemberAdd, Page, ProjectCreate, ProjectOut, ProjectUpdate, UserOut

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectCreate, db: DB, user: CurrentUser) -> Project:
    project = Project(name=body.name.strip(), description=body.description, owner_id=user.id)
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("", response_model=Page[ProjectOut])
def list_projects(db: DB, user: CurrentUser, limit: Annotated[int, Query(ge=1, le=100)] = 20,
                  offset: Annotated[int, Query(ge=0)] = 0) -> dict:
    member_of = select(Membership.project_id).where(Membership.user_id == user.id)
    visible = or_(Project.owner_id == user.id, Project.id.in_(member_of))
    total = db.scalar(select(func.count(Project.id)).where(visible))
    items = db.scalars(select(Project).where(visible).order_by(Project.id.desc()).limit(limit).offset(offset)).all()
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project: MemberProject) -> Project:
    return project


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(body: ProjectUpdate, project: MemberProject, db: DB, user: CurrentUser) -> Project:
    require_owner(project, user)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project: MemberProject, db: DB, user: CurrentUser) -> Response:
    require_owner(project, user)
    db.delete(project)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{project_id}/members", response_model=list[UserOut])
def list_members(project: MemberProject, db: DB) -> list[User]:
    ids = select(Membership.user_id).where(Membership.project_id == project.id)
    return list(db.scalars(select(User).where(or_(User.id == project.owner_id, User.id.in_(ids))).order_by(User.id)))


@router.post("/{project_id}/members", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def add_member(body: MemberAdd, project: MemberProject, db: DB, user: CurrentUser) -> User:
    require_owner(project, user)
    member = db.scalar(select(User).where(User.email == body.email.lower()))
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No user with that email")
    if member.id == project.owner_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "The owner is already part of the project")
    db.add(Membership(project_id=project.id, user_id=member.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Already a member") from None
    return member


@router.delete("/{project_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(user_id: int, project: MemberProject, db: DB, user: CurrentUser) -> Response:
    if user.id != user_id:  # members may leave; only the owner removes others
        require_owner(project, user)
    membership = db.scalar(select(Membership).where(Membership.project_id == project.id,
                                                    Membership.user_id == user_id))
    if membership is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not a member")
    db.delete(membership)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
