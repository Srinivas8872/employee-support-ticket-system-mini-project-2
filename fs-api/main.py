import os

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from google import genai
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from agent.mcp_router import router as mcp_router
from agent.router import router as agent_router
from config import settings
from database import get_db
from models import TaskModel, User, UserRole
from routers.auth import get_current_user
from routers.auth import router as auth_router
from routers.knowledge_base import router as knowledge_base_router
from routers.tickets import router as tickets_router
from routers.triage import router as triage_router
from routers.users import router as users_router
from schemas import ChatRequest, TaskCreate, TaskPatch, TaskRead, TaskUpdate
from utils import build_welcome_message


class TaskNotFound(Exception):
    pass


app = FastAPI(
    title=settings.app_title,
    version=settings.app_version,
    description=settings.app_description,
)

# -----------------------------------------------------------------------------
# Middleware: Security Headers
# -----------------------------------------------------------------------------
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Enforce defensive HTTP security headers across all API responses."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-XSS-Protection"] = "0"
    # Content-Security-Policy suitable for JSON REST APIs (restricts frame embedding and execution)
    if request.url.path not in {"/docs", "/redoc"}:
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    return response


# -----------------------------------------------------------------------------
# Middleware: CORS Configuration
# -----------------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
    max_age=600,
)

# Standard HTTP status titles for RFC 7807 problem details
HTTP_STATUS_TITLES: dict[int, str] = {
    400: "Bad Request",
    401: "Unauthorized",
    403: "Forbidden",
    404: "Not Found",
    409: "Conflict",
    422: "Unprocessable Entity",
    500: "Internal Server Error",
}


# ==========================================
# Exception Handlers (RFC 7807 Problem Details)
# ==========================================

@app.exception_handler(TaskNotFound)
async def task_not_found_handler(request: Request, exc: TaskNotFound):
    return JSONResponse(
        status_code=404,
        media_type="application/problem+json",
        content={
            "type": "about:blank",
            "title": "Not Found",
            "status": 404,
            "detail": str(exc),
        },
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    title = HTTP_STATUS_TITLES.get(exc.status_code, "Error")
    return JSONResponse(
        status_code=exc.status_code,
        media_type="application/problem+json",
        headers=exc.headers,
        content={
            "type": "about:blank",
            "title": title,
            "status": exc.status_code,
            "detail": str(exc.detail),
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        media_type="application/problem+json",
        content={
            "type": "about:blank",
            "title": "Unprocessable Entity",
            "status": 422,
            "detail": "Invalid request data",
        },
    )


@app.exception_handler(IntegrityError)
async def integrity_exception_handler(request: Request, exc: IntegrityError):
    return JSONResponse(
        status_code=409,
        media_type="application/problem+json",
        content={
            "type": "about:blank",
            "title": "Conflict",
            "status": 409,
            "detail": "A database constraint violation or conflict occurred.",
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        media_type="application/problem+json",
        content={
            "type": "about:blank",
            "title": "Internal Server Error",
            "status": 500,
            "detail": "An unexpected error occurred",
        },
    )


# ==========================================
# Router Inclusions
# ==========================================

app.include_router(users_router)
app.include_router(tickets_router)
app.include_router(auth_router)
app.include_router(triage_router)
app.include_router(knowledge_base_router)
app.include_router(agent_router)
app.include_router(mcp_router)


# ==========================================
# Root and Existing Task Endpoints
# ==========================================

@app.get("/")
def read_root() -> dict[str, str]:
    """Return the application welcome message."""
    return {"message": build_welcome_message(settings.app_title)}


# ==========================================
# Chat Streaming Endpoint (Gemini)
# ==========================================

@app.post("/chat")
def chat_stream(request: Request, body: ChatRequest):
    """Stream AI responses progressively from Google Gemini."""
    api_key = settings.google_generative_ai_api_key or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY", "")
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Gemini API key is not configured.",
        )

    model_name = settings.gemini_model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    def generate_chunks():
        client = genai.Client(api_key=api_key)
        try:
            response = client.models.generate_content_stream(
                model=model_name,
                contents=body.message,
            )
            for chunk in response:
                if chunk.text:
                    yield chunk.text
            return
        except Exception as exc:
            err_msg = str(exc)
            # Automatic fallback if configured model is deprecated/not found for this key
            if "404" in err_msg or "NOT_FOUND" in err_msg or "no longer available" in err_msg.lower():
                fallback_model = "gemini-3.5-flash"
                if model_name != fallback_model:
                    try:
                        fallback_response = client.models.generate_content_stream(
                            model=fallback_model,
                            contents=body.message,
                        )
                        for chunk in fallback_response:
                            if chunk.text:
                                yield chunk.text
                        return
                    except Exception:
                        pass
            # Sanitize errors to avoid leaking secrets/paths
            yield "\n[Error: Unable to complete streaming response]"

    return StreamingResponse(
        generate_chunks(),
        media_type="text/plain; charset=utf-8",
    )


def check_task_access(task: TaskModel, current_user: User) -> None:
    """Verify that current_user has permission to access the given task.

    Support staff can access any task (including legacy tasks where owner_id is None).
    Employees can only access their own tasks (task.owner_id == current_user.id).
    """
    if current_user.role == UserRole.SUPPORT_STAFF.value:
        return

    if task.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this task",
        )


# 1. Get all tasks (optional completed filter)
@app.get("/tasks", response_model=list[TaskRead])
def get_tasks(
    completed: bool | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(TaskModel)

    if current_user.role != UserRole.SUPPORT_STAFF.value:
        query = query.filter(TaskModel.owner_id == current_user.id)

    if completed is not None:
        query = query.filter(TaskModel.completed == completed)

    return query.all()


# 2. Get a task by ID
@app.get("/tasks/{task_id}", response_model=TaskRead)
def get_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.get(TaskModel, task_id)

    if task is None:
        raise TaskNotFound(f"Task with ID {task_id} was not found.")

    check_task_access(task, current_user)

    return task


# 3. Create a new task
@app.post(
    "/tasks",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    task: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    new_task = TaskModel(
        title=task.title,
        description=task.description,
        completed=task.completed,
        project_id=task.project_id,
        owner_id=current_user.id,
    )

    db.add(new_task)
    db.commit()
    db.refresh(new_task)

    return new_task


# 4. Update an existing task
@app.put("/tasks/{task_id}", response_model=TaskRead)
def update_task(
    task_id: int,
    task: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing_task = db.get(TaskModel, task_id)

    if existing_task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    check_task_access(existing_task, current_user)

    existing_task.title = task.title
    existing_task.description = task.description
    existing_task.completed = task.completed

    db.commit()
    db.refresh(existing_task)

    return existing_task


@app.patch("/tasks/{task_id}", response_model=TaskRead)
def patch_task(
    task_id: int,
    task: TaskPatch,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing_task = db.get(TaskModel, task_id)

    if existing_task is None:
        raise HTTPException(status_code=404, detail="Task not found")

    check_task_access(existing_task, current_user)

    update_data = task.model_dump(exclude_unset=True)
    update_data.pop("owner_id", None)

    for key, value in update_data.items():
        setattr(existing_task, key, value)

    db.commit()
    db.refresh(existing_task)

    return existing_task


# 5. Delete a task
@app.delete(
    "/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.get(TaskModel, task_id)

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    check_task_access(task, current_user)

    db.delete(task)
    db.commit()

    return Response(status_code=status.HTTP_204_NO_CONTENT)


if __name__ == "__main__":
    uvicorn.run(app, host=settings.host, port=settings.port)
