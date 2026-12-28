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

export async function download(path: string): Promise<void> {
  const response = await fetch(`/api${path}`, {
    method: "POST",
    headers: { "X-CSRF-Token": csrfToken() },
  });
  if (!response.ok) {
    const data: unknown = await response.json().catch(() => null);
    throw new ApiError(response.status, describe((data as { detail?: unknown } | null)?.detail));
  }
  const name = /filename="([^"]+)"/.exec(response.headers.get("content-disposition") ?? "")?.[1];
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = name ?? "proofline-report.html";
  link.click();
  URL.revokeObjectURL(url);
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

export type Repository = {
  id: string;
  name: string;
  active: boolean;
  last_attempt_at: string | null;
};
export type Run = { id: string; status: string; outcomes: Record<string, string> };
export type EvidenceSummary = {
  id: string;
  asset_id: string;
  evidence_type: string;
  collected_at: string;
  outcome: string;
  http_status: number | null;
  record_sha256: string;
};
export type EvidencePage = { total: number; items: EvidenceSummary[] };
export type EvidenceDetail = EvidenceSummary & {
  run_id: string;
  source_uri: string;
  collector_version: string;
  schema_version: number;
  normalised: Record<string, unknown>;
  raw_redacted: string;
  raw_sha256: string;
  normalised_sha256: string;
};

export type Checkpoint = {
  format: string;
  org_id: string;
  seq: number;
  head_hash: string;
  signed_at: string;
  key_id: string;
  public_key: string;
  signature: string;
};
export type Integrity = {
  entries: number;
  head_hash: string | null;
  signing: { available: boolean; public_key: string | null; key_id: string | null };
  checkpoints: Checkpoint[];
};
export type IntegrityReport = {
  ok: boolean;
  verified_at: string;
  entries: number;
  evidence_records: number;
  evaluations: number;
  stored_checkpoints: number;
  anchored_to: number | null;
  problem_count: number;
  problems: { kind: string; detail: string; seq: number | null; evidence_id: string | null }[];
};

export type ControlResult = {
  asset_id: string;
  asset_name: string;
  status: string;
  last_determinate_status: string | null;
  reason: string;
  evaluated_at: string | null;
  evidence_ids: string[];
};
export type Control = {
  id: string;
  title: string;
  iso_refs: string[];
  severity: string;
  remediation: string;
  business_impact: string;
  status: string;
  results: ControlResult[];
};

export type TokenStatus = {
  connected: boolean;
  login: string | null;
  hint: string | null;
  expires_at: string | null;
  connected_at: string | null;
};

export type Finding = {
  id: string;
  asset_name: string;
  control_id: string;
  title: string;
  severity: string;
  business_impact: string;
  remediation: string;
  status: "open" | "in_progress" | "accepted" | "resolved";
  note: string;
  current_result: string;
  reason: string;
  evidence_ids: string[];
  opened_at: string;
  updated_at: string;
};
export type Drift = {
  id: string;
  asset_name: string;
  evidence_type: string;
  field: string;
  before: unknown;
  after: unknown;
  before_evidence_id: string;
  after_evidence_id: string;
  detected_at: string;
};
export type Activity = { seq: number; event_type: string; occurred_at: string; automatic: boolean };
