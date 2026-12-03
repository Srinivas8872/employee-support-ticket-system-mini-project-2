from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import UserCreate, UserRead

router = APIRouter(
    prefix="/api/v1/users",
    tags=["Users"],
)


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user",
)
def create_user(
    user_in: UserCreate,
    db: Session = Depends(get_db),
) -> User:
    """Create a new user. Rejects duplicate emails with HTTP 409."""
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A user with email '{user_in.email}' already exists.",
        )

    new_user = User(
        name=user_in.name,
        email=user_in.email,
        role=user_in.role.value if hasattr(user_in.role, "value") else user_in.role,
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return new_user
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A user with email '{user_in.email}' already exists.",
        ) from exc


@router.get(
    "",
    response_model=list[UserRead],
    summary="List all users",
)
def list_users(
    db: Session = Depends(get_db),
) -> list[User]:
    """Retrieve all users ordered by creation date."""
    return db.query(User).order_by(User.id.asc()).all()


@router.get(
    "/{user_id}",
    response_model=UserRead,
    summary="Retrieve user by ID",
)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
) -> User:
    """Retrieve a single user by their ID. Returns 404 if not found."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with ID {user_id} was not found.",
        )
    return user
