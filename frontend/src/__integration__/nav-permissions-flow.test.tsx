import { screen, waitFor } from "@testing-library/react";
import { HttpResponse, http } from "msw";
import { afterEach, describe, expect, it } from "vitest";

import App from "@/App";
import { createDashboardAuthSession, createSessionUser } from "@/test/mocks/factories";
import { server } from "@/test/mocks/server";
import { renderWithProviders } from "@/test/utils";

// The session has no account inventory or operational grants.
const memberSession = createDashboardAuthSession({
  permissions: ["read", "dashboard:read:own", "api_keys:read:own", "api_keys:write:own"],
  user: createSessionUser({ username: "member", role: { id: "r3", slug: "member", name: "Member", kind: "preset" } }),
});

describe("permission-aware navigation integration", () => {
  afterEach(() => {
    server.events.removeAllListeners("request:start");
  });

  it.each(["/accounts", "/reports", "/Automations/"])("redirects %s before its queries mount", async (path) => {
    server.use(http.get("/api/dashboard-auth/session", () => HttpResponse.json(memberSession)));

    const requests: string[] = [];
    const recordRequest = ({ request }: { request: Request }) => requests.push(new URL(request.url).pathname);
    server.events.on("request:start", recordRequest);
    window.history.pushState({}, "", path);
    renderWithProviders(<App />);

    await waitFor(() => expect(window.location.pathname).toBe("/dashboard"));
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Accounts/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Reports/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Advanced" })).not.toBeInTheDocument();
    const restricted = ["/api/accounts", "/api/reports", "/api/automations", "/api/dashboard/overview", "/api/request-logs"];
    expect(requests.filter((url) => restricted.some((path) => url === path || url.startsWith(path + "/")))).toEqual([]);
  });
});
