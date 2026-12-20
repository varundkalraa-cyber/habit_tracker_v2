from fastapi import APIRouter, Depends

from app.dependencies import get_current_user
from app.models.users import User
from app.schemas.users_schemas import UserResponse


router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me", response_model=UserResponse)
def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    return current_user
