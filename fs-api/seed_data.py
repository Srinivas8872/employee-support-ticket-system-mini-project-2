"""Synthetic Seed Data Script for FS02 Ticket Management API.

CRITICAL SAFETY:
This script strictly requires an explicit isolated target database via --target-db-url
or --target-db-path. It refuses to run against the production database ('tasks.db').
"""

import argparse
import os
import sys
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from models import Comment, Ticket, TicketPriority, TicketStatus, User, UserRole

PROD_DB_NAMES = {"tasks.db", "tasks_backup.db"}


def is_production_database(path_or_url: str) -> bool:
    """Check if the provided path or URL targets a production database file."""
    normalized = path_or_url.replace("\\", "/").lower()
    for prod_name in PROD_DB_NAMES:
        if prod_name in normalized:
            return True
    try:
        resolved = Path(path_or_url).resolve().name.lower()
        if resolved in PROD_DB_NAMES:
            return True
    except Exception:
        pass
    return False


def seed_database(db_url: str) -> dict:
    """Populate the specified isolated database with synthetic data idempotently."""
    engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()

    stats = {
        "users_created": 0,
        "users_existing": 0,
        "tickets_created": 0,
        "tickets_existing": 0,
        "comments_created": 0,
        "comments_existing": 0,
    }

    try:
        # 1. Synthetic Users
        synthetic_users = [
            {"name": "Alice Montgomery", "email": "alice.montgomery@synthetic.corp", "role": UserRole.EMPLOYEE.value},
            {"name": "David Sterling", "email": "david.sterling@synthetic.corp", "role": UserRole.EMPLOYEE.value},
            {"name": "Elena Rostova", "email": "elena.rostova@synthetic.corp", "role": UserRole.SUPPORT_STAFF.value},
            {"name": "Marcus Vance", "email": "marcus.vance@synthetic.corp", "role": UserRole.SUPPORT_STAFF.value},
        ]

        user_instances = {}
        for u_data in synthetic_users:
            existing = session.query(User).filter(User.email == u_data["email"]).first()
            if existing:
                user_instances[u_data["email"]] = existing
                stats["users_existing"] += 1
            else:
                new_user = User(
                    name=u_data["name"],
                    email=u_data["email"],
                    role=u_data["role"],
                )
                session.add(new_user)
                session.flush()
                user_instances[u_data["email"]] = new_user
                stats["users_created"] += 1

        # 2. Synthetic Tickets
        alice = user_instances["alice.montgomery@synthetic.corp"]
        david = user_instances["david.sterling@synthetic.corp"]
        elena = user_instances["elena.rostova@synthetic.corp"]
        marcus = user_instances["marcus.vance@synthetic.corp"]

        synthetic_tickets = [
            {
                "title": "VPN connection drops during peak hours",
                "description": "AnyConnect VPN terminates session every 45 minutes when connected to US-West gateway.",
                "category": "Network",
                "priority": TicketPriority.HIGH.value,
                "status": TicketStatus.IN_PROGRESS.value,
                "user_id": alice.id,
            },
            {
                "title": "Request for PostgreSQL client workstation installation",
                "description": "Need pgAdmin or DBeaver installed on new developer laptop for local database access.",
                "category": "Software",
                "priority": TicketPriority.LOW.value,
                "status": TicketStatus.RESOLVED.value,
                "user_id": david.id,
            },
            {
                "title": "Subsea telemetry monitor screen flickering",
                "description": "Secondary 4K monitor in operations lab flickers intermittently after driver update.",
                "category": "Hardware",
                "priority": TicketPriority.MEDIUM.value,
                "status": TicketStatus.OPEN.value,
                "user_id": alice.id,
            },
            {
                "title": "Cloud sandbox budget threshold alert",
                "description": "Sandbox GCP billing account exceeded 80% monthly alert threshold.",
                "category": "Billing",
                "priority": TicketPriority.HIGH.value,
                "status": TicketStatus.CLOSED.value,
                "user_id": david.id,
            },
        ]

        ticket_instances = []
        for t_data in synthetic_tickets:
            existing = (
                session.query(Ticket)
                .filter(Ticket.title == t_data["title"], Ticket.user_id == t_data["user_id"])
                .first()
            )
            if existing:
                ticket_instances.append(existing)
                stats["tickets_existing"] += 1
            else:
                new_ticket = Ticket(
                    title=t_data["title"],
                    description=t_data["description"],
                    category=t_data["category"],
                    priority=t_data["priority"],
                    status=t_data["status"],
                    user_id=t_data["user_id"],
                )
                session.add(new_ticket)
                session.flush()
                ticket_instances.append(new_ticket)
                stats["tickets_created"] += 1

        # 3. Synthetic Comments
        synthetic_comments = [
            {
                "message": "Assigned to network operations. Running packet capture on US-West firewall.",
                "ticket_id": ticket_instances[0].id,
                "user_id": elena.id,
            },
            {
                "message": "MTU mismatch identified on virtual interface. Applying fix tonight.",
                "ticket_id": ticket_instances[0].id,
                "user_id": marcus.id,
            },
            {
                "message": "Software package pushed via Jamf management. Please verify installation.",
                "ticket_id": ticket_instances[1].id,
                "user_id": elena.id,
            },
            {
                "message": "Verified pgAdmin connects to local dev cluster. Closing ticket.",
                "ticket_id": ticket_instances[1].id,
                "user_id": david.id,
            },
            {
                "message": "Replacement DisplayPort cable dispatched to operations desk.",
                "ticket_id": ticket_instances[2].id,
                "user_id": marcus.id,
            },
            {
                "message": "Budget ceiling increased for end-of-quarter simulation workloads. Closed.",
                "ticket_id": ticket_instances[3].id,
                "user_id": elena.id,
            },
        ]

        for c_data in synthetic_comments:
            existing = (
                session.query(Comment)
                .filter(
                    Comment.message == c_data["message"],
                    Comment.ticket_id == c_data["ticket_id"],
                )
                .first()
            )
            if existing:
                stats["comments_existing"] += 1
            else:
                new_comment = Comment(
                    message=c_data["message"],
                    ticket_id=c_data["ticket_id"],
                    user_id=c_data["user_id"],
                )
                session.add(new_comment)
                stats["comments_created"] += 1

        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        engine.dispose()

    return stats


def main():
    parser = argparse.ArgumentParser(
        description="Idempotent synthetic data seeder for FS02 Ticket Management API (Isolated test databases only)."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--target-db-url",
        type=str,
        help="SQLAlchemy URL for the isolated target database (e.g., sqlite:///./test_seed.db)",
    )
    group.add_argument(
        "--target-db-path",
        type=str,
        help="File path to the isolated target SQLite database file (e.g., ./test_seed.db)",
    )

    args = parser.parse_args()

    target = args.target_db_url or args.target_db_path

    # SAFETY CHECK: Refuse production database targets
    if is_production_database(target):
        print(
            "ERROR: Execution aborted! Seeding production databases ('tasks.db') is strictly prohibited.",
            file=sys.stderr,
        )
        sys.exit(1)

    if args.target_db_path:
        db_path = Path(args.target_db_path).resolve()
        db_url = f"sqlite:///{db_path.as_posix()}"
    else:
        db_url = args.target_db_url

    print(f"Connecting to target database: {db_url}")
    stats = seed_database(db_url)
    print("\n--- Seeding Summary ---")
    print(f"Users:    {stats['users_created']} created, {stats['users_existing']} existing")
    print(f"Tickets:  {stats['tickets_created']} created, {stats['tickets_existing']} existing")
    print(f"Comments: {stats['comments_created']} created, {stats['comments_existing']} existing")
    print("-----------------------")
    print("Synthetic data population completed successfully.")


if __name__ == "__main__":
    main()
