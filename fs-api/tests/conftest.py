import hashlib
import os
import sqlite3
import tempfile
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from database import get_db
from main import app

PROD_DB_PATH = Path("tasks.db")


# ==========================================
# Production Database Safety Guard
# ==========================================

def capture_production_db_state() -> dict:
    """Record production database existence, hash, revision, and row counts."""
    if not PROD_DB_PATH.exists():
        return {"exists": False}

    hasher = hashlib.sha256()
    with open(PROD_DB_PATH, "rb") as f:
        while chunk := f.read(8192):
            hasher.update(chunk)

    conn = sqlite3.connect(str(PROD_DB_PATH))
    try:
        rev = conn.execute("SELECT version_num FROM alembic_version").fetchall()
        projects = conn.execute("SELECT count(*) FROM projects").fetchone()[0]
        tasks = conn.execute("SELECT count(*) FROM tasks").fetchone()[0]
        users = conn.execute("SELECT count(*) FROM users").fetchone()[0]
        tickets = conn.execute("SELECT count(*) FROM tickets").fetchone()[0]
        comments = conn.execute("SELECT count(*) FROM comments").fetchone()[0]
    finally:
        conn.close()

    return {
        "exists": True,
        "hash": hasher.hexdigest(),
        "alembic_revision": rev,
        "projects_count": projects,
        "tasks_count": tasks,
        "users_count": users,
        "tickets_count": tickets,
        "comments_count": comments,
    }


@pytest.fixture(scope="session", autouse=True)
def guard_production_database():
    """Fail the test session if production tasks.db is modified or created unexpectedly."""
    state_before = capture_production_db_state()

    yield

    state_after = capture_production_db_state()
    assert state_before == state_after, (
        f"CRITICAL SAFETY VIOLATION: Production tasks.db was modified during testing!\n"
        f"State Before: {state_before}\n"
        f"State After:  {state_after}"
    )


# ==========================================
# Test Database & Engine Infrastructure
# ==========================================

@pytest.fixture(scope="session")
def test_db_setup():
    """Create a temporary isolated SQLite database, run Alembic migrations, and yield engine/sessionmaker."""
    temp_dir = tempfile.TemporaryDirectory()
    engine = None
    try:
        test_db_path = Path(temp_dir.name) / "test_tickets.db"
        test_db_url = f"sqlite:///{test_db_path.as_posix()}"

        # 1. Run Alembic migrations targeting the temporary test database
        alembic_cfg = Config("alembic.ini")
        alembic_cfg.set_main_option("sqlalchemy.url", test_db_url)
        command.upgrade(alembic_cfg, "head")

        # 2. Create isolated test engine with SQLite foreign key enforcement
        engine = create_engine(test_db_url, connect_args={"check_same_thread": False})

        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        TestingSessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=engine,
        )

        yield {
            "engine": engine,
            "SessionLocal": TestingSessionLocal,
            "db_path": test_db_path,
            "db_url": test_db_url,
        }
    finally:
        if engine is not None:
            engine.dispose()
        temp_dir.cleanup()


@pytest.fixture
def db_session(test_db_setup):
    """Provide a clean database session per test with automatic rollback and table cleanup."""
    SessionLocal = test_db_setup["SessionLocal"]
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        # Clean state between tests for isolation (delete child tables before referenced parents)
        for table in ("comments", "tickets", "tasks", "projects", "users"):
            session.execute(text(f"DELETE FROM {table}"))
        session.commit()
        session.close()


@pytest.fixture
def client(db_session):
    """Provide a FastAPI TestClient bound to the isolated test database session."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
