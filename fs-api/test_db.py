
from database import SessionLocal
from models import Project, TaskModel

# Create a database session
db = SessionLocal()

try:
    # Create a project
    project = Project(
        name="FastAPI Training",
        description="Learning database integration"
    )

    db.add(project)
    db.commit()
    db.refresh(project)

    print("Project created:", project.name)

    # Create tasks connected to this project
    task1 = TaskModel(
        title="Learn SQLAlchemy",
        description="Understand ORM and sessions",
        project_id=project.id
    )

    task2 = TaskModel(
        title="Learn Alembic",
        description="Understand database migrations",
        project_id=project.id
    )

    db.add_all([task1, task2])
    db.commit()

    # Retrieve all projects
    projects = db.query(Project).all()

    print("\nProjects in database:")
    for p in projects:
        print(p.id, p.name)

    # Retrieve tasks
    tasks = db.query(TaskModel).all()

    print("\nTasks in database:")
    for task in tasks:
        print(task.id, task.title, "Project ID:", task.project_id)

finally:
    db.close()
