/**
 * Activity 05: Employee Support Ticket MCP Server (TypeScript SDK).
 *
 * Implements a Model Context Protocol (MCP) server over stdio using the official
 * @modelcontextprotocol/sdk and Node.js native `node:sqlite` DatabaseSync.
 *
 * Exposes read-only tool:
 * - search_tickets(status?, keyword?)
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import { DatabaseSync } from "node:sqlite";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

// -----------------------------------------------------------------------------
// Database Path Resolution (Robust against any CWD)
// -----------------------------------------------------------------------------
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

function getDatabasePath(): string {
  // Candidate 1: relative to src directory
  const candidateFromSrc = path.resolve(__dirname, "../../fs-api/tasks.db");
  if (fs.existsSync(candidateFromSrc)) {
    return candidateFromSrc;
  }
  // Candidate 2: relative to project root CWD
  const candidateFromRoot = path.resolve(process.cwd(), "fs-api/tasks.db");
  if (fs.existsSync(candidateFromRoot)) {
    return candidateFromRoot;
  }
  // Candidate 3: relative to mcp-ts-server CWD
  const candidateFromSubdir = path.resolve(process.cwd(), "../fs-api/tasks.db");
  if (fs.existsSync(candidateFromSubdir)) {
    return candidateFromSubdir;
  }
  return candidateFromSrc;
}

const DB_PATH = getDatabasePath();

// -----------------------------------------------------------------------------
// Types
// -----------------------------------------------------------------------------
interface TicketRow {
  id: number;
  title: string;
  category: string;
  priority: string;
  status: string;
  user_id: number;
}

interface TicketDetailRow extends TicketRow {
  description: string;
  sla_deadline?: string;
  created_at?: string;
  updated_at?: string;
}

// -----------------------------------------------------------------------------
// Database Query Logic
// -----------------------------------------------------------------------------
function searchTicketsFromDb(
  status?: string,
  keyword?: string,
  userId?: number,
  userRole?: string
): TicketRow[] {
  if (!fs.existsSync(DB_PATH)) {
    throw new Error(`Database file not found at: ${DB_PATH}`);
  }

  // Enforce readOnly: true for read operations
  const db = new DatabaseSync(DB_PATH, { readOnly: true });
  try {
    let sql = "SELECT id, title, category, priority, status, user_id FROM tickets";
    const whereClauses: string[] = [];
    const params: (string | number)[] = [];

    // Role-based scoping: standard employees only see their own tickets
    if (userId !== undefined && userRole !== "support_staff") {
      whereClauses.push("user_id = ?");
      params.push(userId);
    }

    if (status && status.trim()) {
      const rawStatus = status.trim();
      const normalizedStatus = rawStatus.toLowerCase().replace(/[\s-]+/g, "_");
      whereClauses.push("(LOWER(status) = LOWER(?) OR LOWER(status) = LOWER(?))");
      params.push(rawStatus, normalizedStatus);
    }

    if (keyword && keyword.trim()) {
      whereClauses.push("(LOWER(title) LIKE LOWER(?) OR LOWER(description) LIKE LOWER(?))");
      const term = `%${keyword.trim()}%`;
      params.push(term, term);
    }

    if (whereClauses.length > 0) {
      sql += " WHERE " + whereClauses.join(" AND ");
    }

    const stmt = db.prepare(sql);
    const rows = stmt.all(...params) as unknown as TicketRow[];
    return rows;
  } finally {
    db.close();
  }
}

function getTicketFromDb(
  ticketId: number,
  requestingUserId?: number,
  requestingUserRole?: string
): TicketDetailRow {
  if (!fs.existsSync(DB_PATH)) {
    throw new Error(`Database file not found at: ${DB_PATH}`);
  }

  const db = new DatabaseSync(DB_PATH, { readOnly: true });
  try {
    const stmt = db.prepare(
      "SELECT id, title, description, category, priority, status, user_id, sla_deadline, created_at, updated_at FROM tickets WHERE id = ?"
    );
    const row = stmt.get(ticketId) as unknown as TicketDetailRow | undefined;
    if (!row) {
      throw new Error(`Ticket #${ticketId} was not found.`);
    }

    // Authorization check: non-support staff cannot inspect other employees' tickets
    if (
      requestingUserId !== undefined &&
      requestingUserRole !== "support_staff" &&
      row.user_id !== requestingUserId
    ) {
      throw new Error(`Access denied: You do not have permission to view ticket #${ticketId}.`);
    }

    return row;
  } finally {
    db.close();
  }
}

function addCommentToDb(
  ticketId: number,
  message: string,
  userId: number,
  approved: boolean
): { success: boolean; comment_id: number; ticket_id: number; user_id: number; message: string } {
  if (!approved) {
    throw new Error("Action cancelled: Human approval is strictly required before persisting a comment.");
  }
  if (!message || !message.trim()) {
    throw new Error("Comment message cannot be empty.");
  }
  if (!fs.existsSync(DB_PATH)) {
    throw new Error(`Database file not found at: ${DB_PATH}`);
  }

  const db = new DatabaseSync(DB_PATH);
  try {
    const checkStmt = db.prepare("SELECT id FROM tickets WHERE id = ?");
    const ticket = checkStmt.get(ticketId);
    if (!ticket) {
      throw new Error(`Ticket #${ticketId} does not exist.`);
    }

    const now = new Date().toISOString();
    const insertStmt = db.prepare(
      "INSERT INTO comments (ticket_id, user_id, message, created_at) VALUES (?, ?, ?, ?) RETURNING id"
    );
    const result = insertStmt.get(ticketId, userId, message.trim(), now) as { id: number };

    return {
      success: true,
      comment_id: result.id,
      ticket_id: ticketId,
      user_id: userId,
      message: message.trim(),
    };
  } finally {
    db.close();
  }
}

// -----------------------------------------------------------------------------
// MCP Server Initialization
// -----------------------------------------------------------------------------
export const server = new McpServer({
  name: "Employee Support Ticket MCP Server TS",
  version: "1.0.0",
});

// -----------------------------------------------------------------------------
// Tool Registration: search_tickets
// -----------------------------------------------------------------------------
server.tool(
  "search_tickets",
  "Search and filter employee support tickets by status or keyword in title and description.",
  {
    status: z
      .string()
      .optional()
      .describe("Optional status filter ('open', 'in_progress', 'resolved', 'closed')."),
    keyword: z
      .string()
      .optional()
      .describe("Optional search term to match within ticket title or description."),
    user_id: z
      .number()
      .optional()
      .describe("Optional authenticated user ID to scope search results."),
    user_role: z
      .string()
      .optional()
      .describe("Optional authenticated user role ('employee' or 'support_staff')."),
  },
  async ({ status, keyword, user_id, user_role }) => {
    try {
      console.error(
        `[MCP Tool Invocation] search_tickets called with status="${status ?? ""}", keyword="${keyword ?? ""}", user_id=${user_id ?? "all"}`
      );

      const tickets = searchTicketsFromDb(status, keyword, user_id, user_role);

      console.error(`[MCP Tool Success] Returned ${tickets.length} tickets from database.`);

      return {
        content: [
          {
            type: "text" as const,
            text: JSON.stringify(tickets, null, 2),
          },
        ],
      };
    } catch (err: unknown) {
      const errorMessage = err instanceof Error ? err.message : String(err);
      console.error(`[MCP Tool Error] search_tickets failed: ${errorMessage}`);

      return {
        isError: true,
        content: [
          {
            type: "text" as const,
            text: `Error searching tickets: ${errorMessage}`,
          },
        ],
      };
    }
  }
);

// -----------------------------------------------------------------------------
// Tool Registration: get_ticket
// -----------------------------------------------------------------------------
server.tool(
  "get_ticket",
  "Retrieve detailed information for a specific ticket by its unique integer ID, including title, description, category, priority, status, and metadata.",
  {
    ticket_id: z.number().describe("The unique integer ID of the ticket to retrieve."),
    requesting_user_id: z.number().optional().describe("Authenticated user ID requesting access."),
    requesting_user_role: z.string().optional().describe("Role of the requesting user ('employee' or 'support_staff')."),
  },
  async ({ ticket_id, requesting_user_id, requesting_user_role }) => {
    try {
      console.error(`[MCP Tool Invocation] get_ticket called for ticket_id=${ticket_id}`);
      const ticket = getTicketFromDb(ticket_id, requesting_user_id, requesting_user_role);
      console.error(`[MCP Tool Success] Retrieved ticket #${ticket_id}`);
      return {
        content: [
          {
            type: "text" as const,
            text: JSON.stringify(ticket, null, 2),
          },
        ],
      };
    } catch (err: unknown) {
      const errorMessage = err instanceof Error ? err.message : String(err);
      console.error(`[MCP Tool Error] get_ticket failed: ${errorMessage}`);
      return {
        isError: true,
        content: [
          {
            type: "text" as const,
            text: `Error retrieving ticket: ${errorMessage}`,
          },
        ],
      };
    }
  }
);

// -----------------------------------------------------------------------------
// Tool Registration: add_comment
// -----------------------------------------------------------------------------
server.tool(
  "add_comment",
  "Add a comment to an existing support ticket. SENSITIVE WRITE ACTION: Requires explicit human approval before database insertion.",
  {
    ticket_id: z.number().describe("The unique integer ID of the ticket to comment on."),
    message: z.string().min(1).describe("The comment message text to record."),
    user_id: z.number().describe("The authenticated user ID from application context (never from arbitrary model input)."),
    approved: z.boolean().describe("Whether explicit human approval has been granted. Must be true to persist changes."),
  },
  async ({ ticket_id, message, user_id, approved }) => {
    try {
      console.error(`[MCP Tool Invocation] add_comment called for ticket_id=${ticket_id}, approved=${approved}`);
      const result = addCommentToDb(ticket_id, message, user_id, approved);
      console.error(`[MCP Tool Success] Persisted comment #${result.comment_id} on ticket #${ticket_id}`);
      return {
        content: [
          {
            type: "text" as const,
            text: JSON.stringify(result, null, 2),
          },
        ],
      };
    } catch (err: unknown) {
      const errorMessage = err instanceof Error ? err.message : String(err);
      console.error(`[MCP Tool Error] add_comment failed: ${errorMessage}`);
      return {
        isError: true,
        content: [
          {
            type: "text" as const,
            text: `Error adding comment: ${errorMessage}`,
          },
        ],
      };
    }
  }
);

// -----------------------------------------------------------------------------
// Server Runner (Stdio Transport)
// -----------------------------------------------------------------------------
async function main() {
  console.error("Starting Employee Support Ticket MCP Server TS...");
  console.error(`Connected to SQLite Database at: ${DB_PATH}`);

  const transport = new StdioServerTransport();
  await server.connect(transport);

  console.error("Employee Support Ticket MCP Server TS is ready and listening on stdio.");
}

// Only auto-run if executed directly
if (process.argv[1] && fileURLToPath(import.meta.url) === path.resolve(process.argv[1])) {
  main().catch((err) => {
    console.error("Fatal error starting MCP Server:", err);
    process.exit(1);
  });
}
