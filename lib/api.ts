import { localAsk } from "./localRetrieval";

/** Where the FastAPI service lives. Same-origin on Vercel; override for other hosts. */
export const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "/api/py";

export interface AskSource {
  id: string;
  title: string;
  kind: "profile" | "capability" | "project" | "certification";
  score: number;
}

export interface AskResult {
  answer: string;
  sources: AskSource[];
  /** "llm" and "extractive" come from FastAPI; "browser" means the API was unreachable. */
  mode: "llm" | "extractive" | "browser";
}

export async function ask(question: string): Promise<AskResult> {
  try {
    const res = await fetch(`${API_BASE}/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    if (res.status === 429) {
      const body = await res.json().catch(() => ({}));
      throw new ApiError(body.detail ?? "Too many questions at once. Wait a minute and try again.");
    }
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return (await res.json()) as AskResult;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    // No API (static hosting, local front end only, or a cold-start failure):
    // answer from the same content in the browser.
    return localAsk(question);
  }
}

export interface ContactPayload {
  name: string;
  email: string;
  message: string;
  website?: string;
}

export interface ContactResult {
  ok: boolean;
  delivered: boolean;
  detail: string;
}

export class ApiError extends Error {}

export async function sendContact(payload: ContactPayload): Promise<ContactResult> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/contact`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch {
    throw new ApiError("The contact service can't be reached.");
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 422 && body?.detail?.[0]?.msg) {
      throw new ApiError(String(body.detail[0].msg).replace(/^Value error, /, ""));
    }
    if ([404, 405, 501].includes(res.status)) {
      throw new ApiError("The contact service isn't available on this host.");
    }
    throw new ApiError(body?.detail ?? "The message couldn't be sent.");
  }
  return body as ContactResult;
}
