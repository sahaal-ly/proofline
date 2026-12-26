export type Health = "checking" | "ok" | "database-unreachable" | "api-unreachable";

export async function fetchHealth(signal?: AbortSignal): Promise<Health> {
  try {
    const response = await fetch("/api/health/ready", { signal });
    const body: unknown = await response.json();
    const database = (body as { database?: unknown } | null)?.database;
    if (response.ok && database === "reachable") return "ok";
    if (database === "unreachable") return "database-unreachable";
    return "api-unreachable";
  } catch {
    return "api-unreachable";
  }
}
