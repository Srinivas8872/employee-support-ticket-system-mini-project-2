import express, { type Request, type Response, type NextFunction } from 'express';
import cors from 'cors';
import dotenv from 'dotenv';
import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';
import { z } from 'zod';
import { streamText } from 'ai';
import { createGoogle, google } from '@ai-sdk/google';

// Resolve current directory and load environment variables
const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// Explicitly load .env from ai-service directory
dotenv.config({ path: path.resolve(__dirname, '../.env') });
dotenv.config();

const PORT = Number(process.env.PORT) || 3001;
const LOG_FILE_PATH = path.resolve(__dirname, '../data/suggestions.jsonl');

// Helper to sanitize sensitive credentials from error logs and client responses
function sanitizeMessage(msg: string): string {
  return msg
    .replace(/key=[a-zA-Z0-9_\-]+/gi, 'key=[REDACTED]')
    .replace(/AIza[a-zA-Z0-9_\-]+/g, '[REDACTED_API_KEY]');
}

// Initialize Google AI provider
const apiKey = process.env.GOOGLE_GENERATIVE_AI_API_KEY || process.env.GEMINI_API_KEY;
const googleProvider = apiKey ? createGoogle({ apiKey }) : google;

// Target model selection with compatibility check
// Requirement 3: Use @ai-sdk/google with Gemini gemini-2.5-flash
let activeModelName = process.env.GEMINI_MODEL || 'gemini-2.5-flash';
let modelResolutionPromise: Promise<string> | null = null;

async function checkAndResolveModel(): Promise<string> {
  const preferredModel = process.env.GEMINI_MODEL || 'gemini-2.5-flash';
  if (!apiKey) return preferredModel;

  try {
    const res = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/${preferredModel}:generateContent?key=${apiKey}`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ contents: [{ parts: [{ text: 'ping' }] }] }),
      }
    );
    const data = (await res.json()) as { error?: { code?: number; message?: string }; candidates?: unknown[] };
    if (data.candidates && data.candidates.length > 0) {
      activeModelName = preferredModel;
      return preferredModel;
    }
    // If Google returns 404 for deprecated gemini-2.5-flash on newer keys, fallback to 3.5-flash
    if (data.error && data.error.code === 404) {
      console.warn(
        `[AI Service Notice] ${preferredModel} is not available for this key. Automatically using gemini-3.5-flash.`
      );
      activeModelName = 'gemini-3.5-flash';
      return 'gemini-3.5-flash';
    }
  } catch (err: unknown) {
    // Non-blocking probe failure
  }
  activeModelName = preferredModel;
  return preferredModel;
}

function getActiveModel(): Promise<string> {
  if (!modelResolutionPromise) {
    modelResolutionPromise = checkAndResolveModel();
  }
  return modelResolutionPromise;
}

// Initialize Express app
const app = express();

// Middleware: CORS for Vite frontend
app.use(
  cors({
    origin: ['http://localhost:5173', 'http://127.0.0.1:5173'],
    methods: ['GET', 'POST', 'OPTIONS'],
    allowedHeaders: ['Content-Type', 'Authorization'],
    credentials: true,
  })
);

// Middleware: Body parsing
app.use(express.json());

// Zod validation schema for POST /api/suggestions
const suggestionRequestSchema = z.object({
  title: z.string().trim().min(1, 'Ticket title cannot be empty'),
  description: z.string().trim(),
  messages: z.array(z.any()).optional(),
});

// Zod validation schema for POST /api/suggestions/log
const logSuggestionSchema = z
  .object({
    ticketId: z.union([z.number(), z.string()]).optional(),
    title: z.string().optional(),
    suggestedCategory: z.string().optional(),
    suggestedPriority: z.string().optional(),
    selectedCategory: z.string().optional(),
    selectedPriority: z.string().optional(),
    status: z.string().optional(),
    action: z.string().optional(),
    reason: z.string().optional(),
    timestamp: z.string().optional(),
  })
  .passthrough()
  .refine((data) => Object.keys(data).length > 0, {
    message: 'Submitted suggestion log data cannot be empty',
  });

/**
 * GET /health
 * Confirms the AI service is online and reports status.
 */
app.get('/health', (_req: Request, res: Response) => {
  res.status(200).json({
    status: 'ok',
    service: 'ai-service',
    model: activeModelName,
    port: PORT,
    timestamp: new Date().toISOString(),
  });
});

/**
 * POST /api/suggestions
 * Accepts ticket title and description, queries Gemini via streamText,
 * and streams UI message parts to be consumed by React useChat().
 */
app.post('/api/suggestions', async (req: Request, res: Response): Promise<void> => {
  const parseResult = suggestionRequestSchema.safeParse(req.body);

  if (!parseResult.success) {
    res.status(400).json({
      error: 'Invalid request body',
      details: parseResult.error.issues.map((i: { message: string }) => i.message),
    });
    return;
  }

  const { title, description } = parseResult.data;

  try {
    const systemPrompt = `You are an AI support specialist for an enterprise Employee Support Ticket Management System.
Analyze the provided support ticket and recommend:
1. Category: Must be strictly one of: Network, Hardware, Software, Account, or General.
2. Priority: Must be strictly one of: low, medium, or high.
   - high: Critical infrastructure outages, severe blockers, widespread disruptions (4h SLA).
   - medium: Standard functional issues, hardware malfunctions, software bugs (24h SLA).
   - low: General questions, minor cosmetic issues, routine requests (72h SLA).
3. Explanation: A concise 1-2 sentence justification for the selected category and priority.

Format your response clearly as:
**Category:** <Category>
**Priority:** <priority>
**Explanation:** <Explanation>`;

    const userPrompt = `Ticket Title: ${title}\nTicket Description: ${description || 'No description provided.'}`;

    const modelToUse = await getActiveModel();
    const result = streamText({
      model: googleProvider(modelToUse),
      system: systemPrompt,
      prompt: userPrompt,
    });

    // Stream the UI message stream response to the client
    result.pipeUIMessageStreamToResponse(res, {
      onError: (err: unknown) => {
        const errMsg = err instanceof Error ? err.message : 'Unknown AI streaming error';
        console.error('[AI Stream Error]:', sanitizeMessage(errMsg));
        return 'An error occurred while generating ticket suggestions.';
      },
    });
  } catch (err: unknown) {
    const rawMessage = err instanceof Error ? err.message : 'Internal Server Error';
    const safeMessage = sanitizeMessage(rawMessage);
    console.error('[AI Service Error]:', safeMessage);

    if (!res.headersSent) {
      res.status(500).json({
        error: 'Failed to generate ticket suggestions',
        message: safeMessage,
      });
    }
  }
});

/**
 * POST /api/suggestions/log
 * Appends accepted or overridden AI suggestions to a local JSONL log file.
 */
app.post('/api/suggestions/log', async (req: Request, res: Response): Promise<void> => {
  const parseResult = logSuggestionSchema.safeParse(req.body);

  if (!parseResult.success) {
    res.status(400).json({
      error: 'Invalid suggestion log data',
      details: parseResult.error.issues.map((i: { message: string }) => i.message),
    });
    return;
  }

  const logData = parseResult.data;
  const entry = {
    ...logData,
    timestamp: logData.timestamp || new Date().toISOString(),
  };

  try {
    await fs.promises.mkdir(path.dirname(LOG_FILE_PATH), { recursive: true });
    await fs.promises.appendFile(
      LOG_FILE_PATH,
      JSON.stringify(entry) + '\n',
      'utf-8'
    );

    res.status(200).json({
      success: true,
      message: 'Suggestion decision successfully logged',
      timestamp: entry.timestamp,
    });
  } catch (err: unknown) {
    const rawMessage = err instanceof Error ? err.message : 'Unknown disk write error';
    console.error('[Log Write Error]:', sanitizeMessage(rawMessage));

    res.status(500).json({
      error: 'Failed to persist suggestion log',
    });
  }
});

// Centralized error handling middleware
app.use((err: unknown, _req: Request, res: Response, _next: NextFunction) => {
  const rawMessage = err instanceof Error ? err.message : 'Internal Server Error';
  console.error('[Unhandled Express Error]:', sanitizeMessage(rawMessage));

  if (!res.headersSent) {
    res.status(500).json({
      error: 'Internal Server Error',
    });
  }
});

// Start the server
const server = app.listen(PORT, async () => {
  console.log(`[AI Service] Server running on http://localhost:${PORT}`);
  // Resolve model availability asynchronously
  activeModelName = await checkAndResolveModel();
  console.log(`[AI Service] Active Gemini model: ${activeModelName}`);
});

export { app, server };
