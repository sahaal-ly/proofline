export type Role = "owner" | "analyst" | "viewer";
export type User = { id: string; email: string };
export type Organisation = { id: string; name: string; slug: string; role: Role };
export type Member = { user_id: string; email: string; role: Role };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

function csrfToken(): string {
  return document.cookie.match(/(?:^|; )proofline_csrf=([^;]*)/)?.[1] ?? "";
}

function describe(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((e: { loc?: string[]; msg?: string }) => `${e.loc?.at(-1)}: ${e.msg}`).join("; ");
  }
  return "the request failed";
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-CSRF-Token"] = csrfToken();
  const response = await fetch(`/api${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 204) return undefined as T;
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(response.status, describe((data as { detail?: unknown } | null)?.detail));
  }
  return data as T;
}
