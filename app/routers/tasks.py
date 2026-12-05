from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select

from ..deps import DB, CurrentUser, MemberProject
from ..models import Membership, Priority, Project, Task, TaskStatus
from ..schemas import Page, TaskCreate, TaskOut, TaskUpdate

router = APIRouter(prefix="/projects/{project_id}/tasks", tags=["tasks"])


def _check_assignee(db: DB, project: Project, assignee_id: int | None) -> None:
    if assignee_id is None or assignee_id == project.owner_id:
        return
    member = db.scalar(select(Membership.id).where(Membership.project_id == project.id,
                                                   Membership.user_id == assignee_id))
    if not member:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Assignee must be a member of the project")


def _get_task(db: DB, project: Project, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None or task.project_id != project.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    return task


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(body: TaskCreate, project: MemberProject, db: DB, user: CurrentUser) -> Task:
    _check_assignee(db, project, body.assignee_id)
    task = Task(project_id=project.id, created_by_id=user.id, **body.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.get("", response_model=Page[TaskOut])
def list_tasks(
    project: MemberProject,
    db: DB,
    status_: Annotated[TaskStatus | None, Query(alias="status")] = None,
    priority: Priority | None = None,
    assignee_id: int | None = None,
    due_before: date | None = None,
    q: Annotated[str | None, Query(max_length=100, description="Search in title and description")] = None,
    sort: Annotated[str, Query(pattern="^-?(created_at|due_date|priority)$")] = "-created_at",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    filters = [Task.project_id == project.id]
    if status_:
        filters.append(Task.status == status_)
    if priority:
        filters.append(Task.priority == priority)
    if assignee_id is not None:
        filters.append(Task.assignee_id == assignee_id)
    if due_before:
        filters.append(Task.due_date <= due_before)
    if q:
        like = f"%{q.lower()}%"
        filters.append(or_(func.lower(Task.title).like(like), func.lower(Task.description).like(like)))

    column = getattr(Task, sort.lstrip("-"))
    order = column.desc() if sort.startswith("-") else column.asc()
    total = db.scalar(select(func.count(Task.id)).where(*filters))
    items = db.scalars(select(Task).where(*filters).order_by(order, Task.id).limit(limit).offset(offset)).all()
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/{task_id}", response_model=TaskOut)
def get_task(task_id: int, project: MemberProject, db: DB) -> Task:
    return _get_task(db, project, task_id)


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(task_id: int, body: TaskUpdate, project: MemberProject, db: DB) -> Task:
    task = _get_task(db, project, task_id)
    changes = body.model_dump(exclude_unset=True)
    if "assignee_id" in changes:
        _check_assignee(db, project, changes["assignee_id"])
    for field, value in changes.items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, project: MemberProject, db: DB) -> Response:
    db.delete(_get_task(db, project, task_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
