from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models import Comment, Ticket, TicketPriority, TicketStatus, User, UserRole
from routers.auth import get_current_user
from schemas import (
    CommentCreate,
    CommentRead,
    PaginatedTicketsResponse,
    TicketCreate,
    TicketPatch,
    TicketRead,
)
from utils import calculate_sla_deadline

router = APIRouter(
    prefix="/api/v1/tickets",
    tags=["Tickets"],
)


def check_ticket_access(ticket: Ticket, current_user: User) -> None:
    """Verify that current_user has permission to access the given ticket.

    Support staff can access any ticket.
    Employees can only access their own tickets (ticket.user_id == current_user.id).
    Raises HTTP 403 Forbidden if permission is denied.
    """
    if current_user.role == UserRole.SUPPORT_STAFF.value:
        return

    if ticket.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this ticket",
        )


# ==========================================
# Ticket Endpoints
# ==========================================

@router.post(
    "",
    response_model=TicketRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new ticket",
)
def create_ticket(
    ticket_in: TicketCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Ticket:
    """Create a new ticket. Creator user_id is derived from authenticated user."""
    priority_val = (
        ticket_in.priority.value
        if hasattr(ticket_in.priority, "value")
        else ticket_in.priority
    )

    created_now = datetime.now(UTC)
    deadline = calculate_sla_deadline(created_now, priority_val)

    new_ticket = Ticket(
        title=ticket_in.title,
        description=ticket_in.description,
        category=ticket_in.category,
        priority=priority_val,
        status=TicketStatus.OPEN.value,
        user_id=current_user.id,
        created_at=created_now,
        updated_at=created_now,
        sla_deadline=deadline,
    )

    try:
        db.add(new_ticket)
        db.commit()
        db.refresh(new_ticket)
        return new_ticket
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Database integrity conflict occurred while creating ticket.",
        ) from exc


@router.get(
    "",
    response_model=PaginatedTicketsResponse,
    summary="List tickets with filtering and pagination",
)
def list_tickets(
    status_filter: TicketStatus | None = Query(default=None, alias="status"),
    priority_filter: TicketPriority | None = Query(default=None, alias="priority"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedTicketsResponse:
    """List tickets with optional status/priority filtering and pagination.

    Support staff can view all tickets.
    Employees can view only their own tickets.
    """
    query = db.query(Ticket)

    if current_user.role != UserRole.SUPPORT_STAFF.value:
        query = query.filter(Ticket.user_id == current_user.id)

    if status_filter is not None:
        status_val = (
            status_filter.value
            if hasattr(status_filter, "value")
            else status_filter
        )
        query = query.filter(Ticket.status == status_val)

    if priority_filter is not None:
        priority_val = (
            priority_filter.value
            if hasattr(priority_filter, "value")
            else priority_filter
        )
        query = query.filter(Ticket.priority == priority_val)

    total = query.count()
    items = query.order_by(Ticket.id.asc()).offset(skip).limit(limit).all()

    return PaginatedTicketsResponse(
        items=items,
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{ticket_id}",
    response_model=TicketRead,
    summary="Retrieve ticket by ID",
)
def get_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Ticket:
    """Retrieve a single ticket by its ID. Returns 404 if not found, 403 if unauthorized."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket with ID {ticket_id} was not found.",
        )

    check_ticket_access(ticket, current_user)

    return ticket


@router.patch(
    "/{ticket_id}",
    response_model=TicketRead,
    summary="Partially update ticket",
)
def patch_ticket(
    ticket_id: int,
    patch_in: TicketPatch,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Ticket:
    """Partially update a ticket. Explicit nulls on required fields are rejected."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket with ID {ticket_id} was not found.",
        )

    check_ticket_access(ticket, current_user)

    update_data = patch_in.model_dump(exclude_unset=True)
    update_data.pop("user_id", None)

    for field, value in update_data.items():
        if hasattr(value, "value"):
            value = value.value
        setattr(ticket, field, value)

    # Recalculate SLA deadline when priority changes, using original created_at
    if "priority" in update_data:
        ticket.sla_deadline = calculate_sla_deadline(ticket.created_at, ticket.priority)

    ticket.updated_at = datetime.now(UTC)

    try:
        db.commit()
        db.refresh(ticket)
        return ticket
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Database integrity conflict occurred while updating ticket.",
        ) from exc


@router.delete(
    "/{ticket_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete ticket and its comments",
)
def delete_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a ticket by ID. Cascade-deletes all associated comments."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket with ID {ticket_id} was not found.",
        )

    check_ticket_access(ticket, current_user)

    db.delete(ticket)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ==========================================
# Comment Endpoints
# ==========================================

@router.post(
    "/{ticket_id}/comments",
    response_model=CommentRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add comment to ticket",
)
def create_comment(
    ticket_id: int,
    comment_in: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Comment:
    """Add a new comment to a ticket. Author user_id is derived from authenticated user."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket with ID {ticket_id} was not found.",
        )

    check_ticket_access(ticket, current_user)

    new_comment = Comment(
        message=comment_in.message,
        ticket_id=ticket_id,
        user_id=current_user.id,
    )

    try:
        db.add(new_comment)
        db.commit()
        db.refresh(new_comment)
        return new_comment
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Database integrity conflict occurred while creating comment.",
        ) from exc


@router.get(
    "/{ticket_id}/comments",
    response_model=list[CommentRead],
    summary="List comments for a ticket",
)
def list_comments(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Comment]:
    """Retrieve all comments for a ticket ordered by ID ascending."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket with ID {ticket_id} was not found.",
        )

    check_ticket_access(ticket, current_user)

    return (
        db.query(Comment)
        .filter(Comment.ticket_id == ticket_id)
        .order_by(Comment.id.asc())
        .all()
    )
