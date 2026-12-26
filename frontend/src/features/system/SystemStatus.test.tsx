// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SystemStatus } from "./SystemStatus";

// Fixture responses; no real API is called.
function respondWith(status: number, body: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => Promise.resolve(new Response(JSON.stringify(body), { status }))),
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("SystemStatus", () => {
  it.each([
    [200, { database: "reachable" }, "API and database reachable"],
    [503, { database: "unreachable" }, "API running, database unreachable"],
    [502, {}, "API unreachable"],
  ])("shows the state for HTTP %i", async (status, body, label) => {
    respondWith(status, body);
    render(<SystemStatus />);
    expect(await screen.findByText(label)).toBeTruthy();
  });

  it("reports the API as unreachable when the request fails", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("fixture"))));
    render(<SystemStatus />);
    expect(await screen.findByText("API unreachable")).toBeTruthy();
  });
});
