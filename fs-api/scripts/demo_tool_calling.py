"""Activity 03: Native Gemini Function and Tool Calling in Applications.

Demonstrates genuine multi-turn Gemini function calling against the Employee Support Ticket backend.

Workflow:
1. User submits natural language query.
2. Gemini evaluates query against native Tool declarations (FunctionDeclaration).
3. Gemini emits a native `function_call` specifying the tool and arguments.
4. Application executes the tool (search_tickets or get_ticket) against SQLite backend.
5. Application feeds execution results back to Gemini via Part.from_function_response().
6. Gemini synthesizes a final natural language answer for the user.

Tools:
1. search_tickets(status, keyword)
2. get_ticket(ticket_id)
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

# Add fs-api to sys.path
FS_API_DIR = Path(__file__).resolve().parent.parent
if str(FS_API_DIR) not in sys.path:
    sys.path.insert(0, str(FS_API_DIR))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(FS_API_DIR / ".env")

from database import SessionLocal  # noqa: E402
from models import Ticket  # noqa: E402

# -----------------------------------------------------------------------------
# 1. Tool Schemas (JSON Schema Specification & Gemini Tool Conversion)
# -----------------------------------------------------------------------------
TOOL_SCHEMAS = [
    {
        "name": "search_tickets",
        "description": "Search and filter tickets by status ('open', 'in_progress', 'resolved', 'closed') or keyword in title/description.",
        "parameters": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "description": "Optional status filter ('open', 'in_progress', 'resolved', 'closed').",
                },
                "keyword": {
                    "type": "string",
                    "description": "Optional search term to match within ticket title or description.",
                },
            },
        },
    },
    {
        "name": "get_ticket",
        "description": "Retrieve detailed information for a single ticket by its ticket ID (e.g. 1, 'TKT101').",
        "parameters": {
            "type": "object",
            "properties": {
                "ticket_id": {
                    "type": "string",
                    "description": "The unique ticket ID or identifier string (e.g. 'TKT101', '1').",
                },
            },
            "required": ["ticket_id"],
        },
    },
]


def build_gemini_tools() -> list[Any]:
    """Convert tool specifications into google-genai Tool and FunctionDeclaration objects."""
    from google.genai import types

    search_tickets_decl = types.FunctionDeclaration(
        name="search_tickets",
        description="Search and filter tickets by status ('open', 'in_progress', 'resolved', 'closed') or keyword in title/description.",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "status": types.Schema(
                    type=types.Type.STRING,
                    description="Optional status filter ('open', 'in_progress', 'resolved', 'closed').",
                ),
                "keyword": types.Schema(
                    type=types.Type.STRING,
                    description="Optional search term to match within ticket title or description.",
                ),
            },
        ),
    )

    get_ticket_decl = types.FunctionDeclaration(
        name="get_ticket",
        description="Retrieve detailed information for a single ticket by its ticket ID (e.g. 1, 'TKT101').",
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "ticket_id": types.Schema(
                    type=types.Type.STRING,
                    description="The unique ticket ID or identifier string (e.g. 'TKT101', '1').",
                ),
            },
            required=["ticket_id"],
        ),
    )

    return [types.Tool(function_declarations=[search_tickets_decl, get_ticket_decl])]


# -----------------------------------------------------------------------------
# 2. Tool Implementations (Backend Execution against Database)
# -----------------------------------------------------------------------------
def search_tickets(status: str | None = None, keyword: str | None = None) -> list[dict[str, Any]]:
    """Execute search query against backend tickets database."""
    db = SessionLocal()
    try:
        query = db.query(Ticket)
        if status:
            query = query.filter(Ticket.status.ilike(status.strip()))
        if keyword:
            term = f"%{keyword.strip()}%"
            query = query.filter(Ticket.title.ilike(term) | Ticket.description.ilike(term))

        tickets = query.all()
        return [
            {
                "id": t.id,
                "title": t.title,
                "category": t.category,
                "priority": t.priority,
                "status": t.status,
                "user_id": t.user_id,
            }
            for t in tickets
        ]
    finally:
        db.close()


def get_ticket(ticket_id: int | str | None) -> dict[str, Any]:
    """Retrieve details for a single ticket by ID."""
    if ticket_id is None:
        return {"found": False, "error": "No ticket_id provided."}

    db = SessionLocal()
    try:
        id_str = str(ticket_id).strip()
        digits = re.findall(r"\d+", id_str)
        numeric_id = int(digits[0]) if digits else None

        if numeric_id is not None:
            t = db.query(Ticket).filter(Ticket.id == numeric_id).first()
            if t:
                return {
                    "found": True,
                    "id": t.id,
                    "title": t.title,
                    "description": t.description,
                    "category": t.category,
                    "priority": t.priority,
                    "status": t.status,
                    "user_id": t.user_id,
                    "created_at": str(t.created_at),
                }

        return {
            "found": False,
            "ticket_id": ticket_id,
            "message": f"Ticket '{ticket_id}' not found in the database.",
        }
    finally:
        db.close()


def execute_tool(tool_name: str, arguments: dict[str, Any]) -> Any:
    """Dispatcher invoking the requested backend tool safely."""
    if tool_name == "search_tickets":
        return search_tickets(
            status=arguments.get("status"),
            keyword=arguments.get("keyword"),
        )
    elif tool_name == "get_ticket":
        ticket_id = arguments.get("ticket_id") or arguments.get("id")
        return get_ticket(ticket_id=ticket_id)
    else:
        raise ValueError(f"Unknown tool name: {tool_name}")


# -----------------------------------------------------------------------------
# 3. Deterministic Mock Selector (Offline / Fallback Mode)
# -----------------------------------------------------------------------------
def mock_tool_selector(question: str) -> dict[str, Any]:
    """Deterministic rule-based mock selector for offline evaluation."""
    q_lower = question.lower().strip()

    ticket_match = re.search(r"ticket\s+([A-Za-z0-9_-]+)", question, re.IGNORECASE)
    if ("show me ticket" in q_lower or "retrieve ticket" in q_lower or "get ticket" in q_lower) and ticket_match:
        return {
            "tool": "get_ticket",
            "arguments": {"ticket_id": ticket_match.group(1).upper()},
            "selector": "mock-rules",
        }

    status = None
    if "open" in q_lower:
        status = "open"
    elif "resolved" in q_lower:
        status = "resolved"
    elif "in_progress" in q_lower or "in progress" in q_lower:
        status = "in_progress"
    elif "closed" in q_lower:
        status = "closed"

    keyword = None
    if "containing" in q_lower:
        parts = re.split(r"containing\s+", question, flags=re.IGNORECASE)
        if len(parts) > 1:
            keyword = parts[1].strip().rstrip(".?!")
    elif "about" in q_lower:
        parts = re.split(r"about\s+", question, flags=re.IGNORECASE)
        if len(parts) > 1:
            keyword = parts[1].strip().rstrip(".?!")

    return {
        "tool": "search_tickets",
        "arguments": {k: v for k, v in {"status": status, "keyword": keyword}.items() if v is not None},
        "selector": "mock-rules",
    }


# -----------------------------------------------------------------------------
# 4. Native Gemini Function Calling Loop
# -----------------------------------------------------------------------------
MAX_TURNS = 5


def run_gemini_function_call(question: str) -> dict[str, Any]:
    """Execute the complete multi-turn Gemini native tool calling loop.

    1. Submits user prompt with declared tools.
    2. Intercepts native `function_call`.
    3. Runs backend tool in Python.
    4. Posts `Part.from_function_response` back to Gemini.
    5. Returns final synthesized natural language response.
    """
    api_key = os.getenv("GOOGLE_GENERATIVE_AI_API_KEY", "")
    if not api_key:
        return {
            "error": "Missing GOOGLE_GENERATIVE_AI_API_KEY environment variable.",
            "mode": "gemini",
            "tool": None,
            "arguments": {},
            "execution_result": None,
            "final_response": "API Key is not configured.",
            "status": "FAIL",
        }

    model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        tools = build_gemini_tools()
        config = types.GenerateContentConfig(
            tools=tools,
            temperature=0.0,
        )

        contents = [
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=question)],
            )
        ]

        detected_tool: str | None = None
        detected_args: dict[str, Any] = {}
        execution_result: Any = None
        final_response_text: str = ""

        print(f"       -> [Stage 1: User Query Sent] Query submitted to model '{model_name}' with 2 tool declarations.")

        # Multi-turn tool execution loop with loop guard
        for turn in range(MAX_TURNS):
            turn_number = turn + 1
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )

            # Check if Gemini invoked a tool via function_calls
            function_calls = getattr(response, "function_calls", None)

            if function_calls:
                call = function_calls[0]
                detected_tool = call.name
                detected_args = dict(call.args or {})

                print(f"       -> [Stage 2: Gemini Tool Call Received] (Turn {turn_number}) Model emitted function_call:")
                print(f"          Tool: {detected_tool} | Arguments: {json.dumps(detected_args)}")

                # Execute Python tool against SQLite database
                print(f"       -> [Stage 3: Local SQLite Execution] Executing '{detected_tool}' against database...")
                execution_result = execute_tool(detected_tool, detected_args)
                result_preview = str(execution_result)[:90] + "..." if len(str(execution_result)) > 90 else str(execution_result)
                print(f"          DB Result: {result_preview}")

                # Append model candidate turn to conversation history
                candidate_content = response.candidates[0].content
                contents.append(candidate_content)

                # Return tool response turn using Part.from_function_response
                print("       -> [Stage 4: Return Function Response] Sending Part.from_function_response back to Gemini...")
                func_response_part = types.Part.from_function_response(
                    name=detected_tool,
                    response={"result": execution_result},
                )
                contents.append(
                    types.Content(
                        role="user",
                        parts=[func_response_part],
                    )
                )
            else:
                # Gemini generated the final natural language answer
                final_response_text = getattr(response, "text", "") or ""
                print(f"       -> [Stage 5: Final AI Response Received] (Turn {turn_number}) Gemini synthesized final response.")
                break
        else:
            final_response_text = "Loop guard reached: maximum turns exceeded."

        return {
            "mode": f"gemini ({model_name})",
            "tool": detected_tool,
            "arguments": detected_args,
            "execution_result": execution_result,
            "final_response": final_response_text.strip(),
            "status": "PASS" if detected_tool else "FAIL",
            "error": None,
        }

    except Exception as exc:
        return {
            "error": str(exc),
            "mode": f"gemini ({model_name})",
            "tool": None,
            "arguments": {},
            "execution_result": None,
            "final_response": f"API Error: {exc}",
            "status": "FAIL",
        }


# -----------------------------------------------------------------------------
# 5. Demonstration Test Suite
# -----------------------------------------------------------------------------
QUESTIONS = [
    {
        "id": "Q1",
        "question": "Find all open tickets.",
        "expected_tool": "search_tickets",
        "expected_args_subset": {"status": "open"},
    },
    {
        "id": "Q2",
        "question": "Show me ticket TKT101.",
        "expected_tool": "get_ticket",
        "expected_args_subset": {"ticket_id": "TKT101"},
    },
    {
        "id": "Q3",
        "question": "Search for tickets containing login issues.",
        "expected_tool": "search_tickets",
        "expected_args_subset": {"keyword": "login issues"},
    },
    {
        "id": "Q4",
        "question": "Retrieve ticket TKT102.",
        "expected_tool": "get_ticket",
        "expected_args_subset": {"ticket_id": "TKT102"},
    },
    {
        "id": "Q5",
        "question": "Find all resolved tickets.",
        "expected_tool": "search_tickets",
        "expected_args_subset": {"status": "resolved"},
    },
]


def run_demonstration(mock: bool = False) -> list[dict[str, Any]]:
    """Run the 5-question demonstration in either native Gemini or mock mode."""
    mode_name = "Mock Rule Selector (Offline)" if mock else "Native Gemini Function Calling"
    print("=" * 80)
    print("ACTIVITY 03: FUNCTION & TOOL CALLING DEMONSTRATION")
    print(f"Mode: {mode_name}")
    print("=" * 80)

    results = []
    passed_count = 0

    for item in QUESTIONS:
        qid = item["id"]
        q_text = item["question"]
        expected_tool = item["expected_tool"]

        print(f"\n[{qid}] User Question: \"{q_text}\"")

        if mock:
            print("     Execution Engine:   Mock Selector (Offline Mode)")
            print("       -> [Mock Rule Parsing] Matching query against rule-based patterns...")
            sel = mock_tool_selector(q_text)
            selected_tool = sel.get("tool")
            args = sel.get("arguments", {})
            print(f"       -> [Mock Tool Dispatched] Selected tool: '{selected_tool}' | Arguments: {json.dumps(args)}")
            print(f"       -> [Local SQLite Execution] Executing '{selected_tool}' against SQLite backend...")
            exec_res = execute_tool(selected_tool, args)
            db_preview = str(exec_res)[:90] + "..." if len(str(exec_res)) > 90 else str(exec_res)
            print(f"          DB Result: {db_preview}")
            print("       -> [Mock Response Synthesis] Generating simulated summary response.")
            final_resp = f"[Mock Synthesis] Performed {selected_tool} with arguments {json.dumps(args)}."
            err = None
            mode_label = "mock-rules"
            tool_match = (selected_tool == expected_tool)
        else:
            active_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
            print(f"     Execution Engine:   Native Gemini Function Calling ({active_model})")
            res = run_gemini_function_call(q_text)
            selected_tool = res.get("tool")
            args = res.get("arguments", {})
            exec_res = res.get("execution_result")
            final_resp = res.get("final_response", "")
            err = res.get("error")
            mode_label = res.get("mode", "gemini")
            tool_match = (selected_tool == expected_tool)

        status = "PASS" if tool_match and not err else "FAIL"
        if status == "PASS":
            passed_count += 1

        print("     ------------------------------------------------------------------------")
        print(f"     Tool Selected:      {selected_tool} (Expected: {expected_tool})")
        print(f"     Arguments:          {json.dumps(args)}")
        print(f"     Database Output:    {str(exec_res)[:120]}..." if str(exec_res) else "     Database Output:    None")
        print(f"     Final AI Response:  {final_resp[:160]}..." if len(final_resp) > 160 else f"     Final AI Response:  {final_resp}")
        print(f"     Evaluation Status:  {status}")
        if err:
            print(f"     Reported Error:     {err}")
            # Circuit breaker: Halt remaining requests immediately if quota/rate limit is reached
            err_str = str(err)
            if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "quota" in err_str.lower():
                print("\n" + "!" * 80)
                print("[CIRCUIT BREAKER TRIGGERED] Gemini API Quota Exhaustion (HTTP 429 / RESOURCE_EXHAUSTED).")
                print("Daily request quota is exhausted for this key. Halting remaining live API calls.")
                print("!" * 80)
                # Halt remaining iterations
                break

        results.append({
            "id": qid,
            "question": q_text,
            "expected_tool": expected_tool,
            "selected_tool": selected_tool,
            "arguments": args,
            "execution_result": exec_res,
            "final_response": final_resp,
            "status": status,
            "error": err,
            "mode": mode_label,
        })

    print("\n" + "=" * 80)
    print(f"SUMMARY: {passed_count}/{len(QUESTIONS)} Scenarios Passed")
    print("=" * 80)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Demonstrate Gemini Native Function Calling.")
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Run offline using deterministic mock rule selector instead of live Gemini API.",
    )
    args = parser.parse_args()
    run_demonstration(mock=args.mock)


if __name__ == "__main__":
    main()
