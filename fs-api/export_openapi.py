"""Export OpenAPI specification to openapi.json in the project root."""

import json
from pathlib import Path
from main import app

OUTPUT_PATH = Path("openapi.json")


def export_openapi() -> dict:
    """Generate and write openapi.json from the active FastAPI application."""
    schema = app.openapi()

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2, ensure_ascii=False)

    print(f"OpenAPI JSON successfully exported to: {OUTPUT_PATH.resolve()}")
    return schema


def main():
    schema = export_openapi()

    # Validate exported JSON
    with open(OUTPUT_PATH, "r", encoding="utf-8") as f:
        loaded = json.load(f)

    assert loaded == schema, "Exported schema does not match in-memory schema!"
    paths = loaded.get("paths", {})

    print(f"Total paths exported: {len(paths)}")
    required_paths = [
        "/",
        "/tasks",
        "/tasks/{task_id}",
        "/api/v1/users",
        "/api/v1/users/{user_id}",
        "/api/v1/tickets",
        "/api/v1/tickets/{ticket_id}",
        "/api/v1/tickets/{ticket_id}/comments",
    ]

    for req_path in required_paths:
        assert req_path in paths, f"Missing expected path in OpenAPI export: {req_path}"

    print("All required paths verified in openapi.json.")


if __name__ == "__main__":
    main()
