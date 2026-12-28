// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { createQueryClient } from "../lib/queryClient";
import { App } from "./App";

// Fixture API: paths map to [status, body]. No real server is called.
function fixtureApi(routes: Record<string, [number, unknown]>) {
  const fetch = vi.fn((url: string, _init?: RequestInit) => {
    const [status, body] = routes[url] ?? [404, { detail: "not found" }];
    return Promise.resolve(new Response(JSON.stringify(body), { status }));
  });
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

function show(path: string) {
  const client = createQueryClient();
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const org = { id: "o1", name: "Fixture Ltd", slug: "fixture", role: "viewer" };
const signedIn: Record<string, [number, unknown]> = {
  "/api/auth/me": [200, { id: "u1", email: "viewer@example.com" }],
  "/api/organisations": [200, [org]],
  "/api/organisations/o1/members": [
    200,
    [{ user_id: "u1", email: "viewer@example.com", role: "viewer" }],
  ],
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("App", () => {
  it("sends anonymous visitors to the sign-in screen", async () => {
    fixtureApi({ "/api/auth/me": [401, { detail: "not signed in" }] });
    show("/settings");
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeTruthy();
  });

  it("shows the server's error when sign-in fails", async () => {
    fixtureApi({
      "/api/auth/me": [401, {}],
      "/api/auth/login": [401, { detail: "wrong email or password" }],
    });
    show("/login");
    fireEvent.change(await screen.findByLabelText("Email"), { target: { value: "a@b.com" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "fixture" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect((await screen.findByRole("alert")).textContent).toBe("wrong email or password");
  });

  it("offers a viewer no member controls", async () => {
    fixtureApi(signedIn);
    show("/settings");
    await waitFor(() => expect(screen.getAllByRole("row")).toHaveLength(2));
    expect(screen.queryByRole("button", { name: "Remove" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Add member" })).toBeNull();
  });

  it("sends the CSRF token on writes", async () => {
    document.cookie = "proofline_csrf=fixture-token";
    const fetch = fixtureApi({ ...signedIn, "/api/auth/logout": [200, null] });
    show("/");
    fireEvent.click(await screen.findByRole("button", { name: "Sign out" }));
    await waitFor(() =>
      expect(fetch).toHaveBeenCalledWith(
        "/api/auth/logout",
        expect.objectContaining({ headers: { "X-CSRF-Token": "fixture-token" } }),
      ),
    );
  });

  it("returns to the sign-in screen after signing out", async () => {
    fixtureApi({ ...signedIn, "/api/auth/logout": [200, null] });
    show("/");
    fireEvent.click(await screen.findByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeTruthy();
  });

  it("returns to the sign-in screen when the session has expired", async () => {
    fixtureApi({ ...signedIn, "/api/organisations/o1/members": [401, { detail: "not signed in" }] });
    show("/settings");
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeTruthy();
  });

  it("lets a viewer see repositories without any editing controls", async () => {
    fixtureApi({
      ...signedIn,
      "/api/organisations/o1/repositories": [
        200,
        [{ id: "r1", name: "fixture-org/repo", active: true, last_attempt_at: null }],
      ],
    });
    show("/repositories");
    expect(await screen.findByText("fixture-org/repo")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Collect now" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Add" })).toBeNull();
  });

  it("shows a labelled empty state when there is no evidence", async () => {
    fixtureApi({
      ...signedIn,
      "/api/organisations/o1/repositories": [200, []],
      "/api/organisations/o1/evidence?limit=25&offset=0": [200, { total: 0, items: [] }],
    });
    show("/evidence");
    expect(await screen.findByText(/No evidence yet/)).toBeTruthy();
  });

  it("renders hostile stored text as text, not markup", async () => {
    const hostile = '<img src=x onerror="alert(1)">';
    fixtureApi({
      ...signedIn,
      "/api/organisations/o1/evidence/e1": [
        200,
        {
          id: "e1",
          evidence_type: "github.repository",
          outcome: "collected",
          http_status: 200,
          source_uri: "https://api.github.com/repos/a/b",
          collected_at: "2026-01-01T00:00:00Z",
          normalised: { name: hostile },
          raw_redacted: hostile,
        },
      ],
    });
    show("/evidence/e1");
    expect(await screen.findByText(hostile)).toBeTruthy();
    expect(document.querySelector("img")).toBeNull();
  });

  it("claims nothing until verification runs, then lists what failed", async () => {
    const signing = { available: true, public_key: "a".repeat(64), key_id: "fixture" };
    fixtureApi({
      ...signedIn,
      "/api/organisations/o1/integrity": [
        200,
        { entries: 5, head_hash: "b".repeat(64), signing, checkpoints: [] },
      ],
      "/api/organisations/o1/integrity/verify": [
        200,
        {
          ok: false,
          verified_at: "2026-01-01T00:00:00Z",
          entries: 5,
          evidence_records: 3,
          stored_checkpoints: 0,
          anchored_to: null,
          problem_count: 1,
          problems: [
            { kind: "evidence_changed", detail: "response no longer matches its hash", seq: null, evidence_id: "e1" },
          ],
        },
      ],
    });
    show("/integrity");
    expect(await screen.findByText("Not verified in this visit.")).toBeTruthy();
    expect(screen.queryByText("No problems found")).toBeNull();
    // The fixture user is a viewer.
    expect(screen.queryByRole("button", { name: "Sign checkpoint" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Verify now" }));
    expect(await screen.findByText("1 problem(s) found")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Open record" })).toBeTruthy();
  });

  it("sends a chosen checkpoint file with verification", async () => {
    const fetch = fixtureApi(signedIn);
    show("/integrity");
    const file = new File([JSON.stringify({ seq: 5 })], "checkpoint.json");
    fireEvent.change(await screen.findByLabelText("Saved checkpoint (optional)"), {
      target: { files: [file] },
    });
    await waitFor(async () => {
      fireEvent.click(screen.getByRole("button", { name: /Verify/ }));
      expect(fetch).toHaveBeenCalledWith(
        "/api/organisations/o1/integrity/verify",
        expect.objectContaining({ body: JSON.stringify({ checkpoint: { seq: 5 } }) }),
      );
    });
  });

  it("shows each control's status, reason and evidence, and filters by status", async () => {
    const base = { iso_refs: ["8.4"], severity: "high", remediation: "Fixture fix." };
    const result = {
      asset_id: "a1", asset_name: "fixture/repo", last_determinate_status: "FAIL",
      reason: "Fixture reason.", evaluated_at: null, evidence_ids: ["e1"],
    };
    fixtureApi({
      ...signedIn,
      "/api/organisations/o1/controls": [
        200,
        [
          { ...base, id: "PL-GH-01", title: "Stale one", status: "STALE_EVIDENCE",
            results: [{ ...result, status: "STALE_EVIDENCE" }] },
          { ...base, id: "PL-GH-05", title: "Unbuilt one", status: "NOT_TESTED",
            results: [] },
        ],
      ],
    });
    show("/controls");
    expect(await screen.findByText("Fixture reason.")).toBeTruthy();
    expect(screen.getByText("was FAIL")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Evidence 1" })).toBeTruthy();
    expect(screen.getByText("No repositories are monitored.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Filter by status"), {
      target: { value: "NOT_TESTED" },
    });
    expect(screen.queryByText("Stale one")).toBeNull();
    expect(screen.getByText("Unbuilt one")).toBeTruthy();
  });

  it("offers a viewer no way to connect or remove a token", async () => {
    fixtureApi({
      ...signedIn,
      "/api/organisations/o1/github-token": [
        200,
        { connected: true, login: "fixture-user", hint: "0000", expires_at: null, connected_at: null },
      ],
    });
    show("/integrations");
    expect(await screen.findByText("Only owners manage the token.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Remove token" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Connect" })).toBeNull();
  });

  it("clears the token field once it is sent", async () => {
    const fetch = fixtureApi({
      ...signedIn,
      "/api/organisations": [200, [{ ...org, role: "owner" }]],
      "/api/organisations/o1/github-token": [200, { connected: false }],
    });
    show("/integrations");
    const input = await screen.findByLabelText<HTMLInputElement>("Fine-grained token");
    expect(input.type).toBe("password");
    fireEvent.change(input, { target: { value: "fixture-token-value" } });
    fireEvent.click(screen.getByRole("button", { name: "Connect" }));
    expect(input.value).toBe("");
    await waitFor(() =>
      expect(fetch).toHaveBeenCalledWith(
        "/api/organisations/o1/github-token",
        expect.objectContaining({ method: "PUT" }),
      ),
    );
  });

  it("shows real counts and empty states on the dashboard, with no report for viewers", async () => {
    fixtureApi({
      ...signedIn,
      "/api/organisations/o1/controls": [200, []],
      "/api/organisations/o1/findings": [200, []],
      "/api/organisations/o1/drift?limit=5": [200, []],
      "/api/organisations/o1/repositories": [200, []],
      "/api/organisations/o1/github-token": [200, { connected: false }],
      "/api/organisations/o1/integrity/activity": [200, []],
    });
    show("/");
    expect(await screen.findByText("No findings are open.")).toBeTruthy();
    expect(await screen.findByText("No changes have been detected.")).toBeTruthy();
    expect(screen.getByText("No repositories are monitored.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Download PDF report" })).toBeNull();
  });

  it("offers a viewer no way to change a finding", async () => {
    fixtureApi({
      ...signedIn,
      "/api/organisations/o1/findings": [
        200,
        [{ id: "f1", asset_name: "fixture/repo", control_id: "PL-GH-01", title: "Fixture finding",
           severity: "high", business_impact: "Fixture impact.", remediation: "Fixture fix.",
           status: "open", note: "", current_result: "FAIL", reason: "Fixture reason.",
           evidence_ids: [], opened_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z" }],
      ],
    });
    show("/findings");
    expect(await screen.findByText("Fixture impact.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Save" })).toBeNull();
  });
});
