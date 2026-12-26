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
});
