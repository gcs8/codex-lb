import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";

import App from "@/App";
import { createAccountSummary, createDashboardSettings } from "@/test/mocks/factories";
import { server } from "@/test/mocks/server";
import { SettingsUpdateRequestSchema } from "@/features/settings/schemas";
import { renderWithProviders } from "@/test/utils";

describe("accounts flow integration", () => {
  it("supports account selection and pause/resume actions", async () => {
    const user = userEvent.setup({ delay: null });

    window.history.pushState({}, "", "/accounts");
    renderWithProviders(<App />);

    expect(await screen.findByRole("heading", { name: "Accounts" })).toBeInTheDocument();
    expect((await screen.findAllByText("primary@example.com")).length).toBeGreaterThan(0);
    expect(screen.getByText("secondary@example.com")).toBeInTheDocument();

    await user.click(screen.getByText("secondary@example.com"));
    expect(await screen.findByText("Token Status")).toBeInTheDocument();

    const resumeButton = screen.queryByRole("button", { name: "Resume" });
    if (resumeButton) {
      await user.click(resumeButton);
      await waitFor(() => {
        expect(screen.getByRole("button", { name: "Pause" })).toBeInTheDocument();
      });
    } else {
      await user.click(screen.getByRole("button", { name: "Pause" }));
      await waitFor(() => {
        expect(screen.getByRole("button", { name: "Resume" })).toBeInTheDocument();
      });
    }
  });

  it("saves an explicit quota policy and removes only its key when restoring the default", async () => {
    const user = userEvent.setup({ delay: null });
    const spark = { quotaKey: "codex_spark", displayLabel: "Spark", routingPolicy: "burn_first" } as const;
    const account = createAccountSummary({
      additionalQuotas: [{ ...spark, limitName: "codex_other", meteredFeature: "codex_bengalfox" }],
    });
    let settings = createDashboardSettings({
      version: 5,
      additionalQuotaPolicies: [{ ...spark, modelIds: [] }],
      additionalQuotaRoutingPolicies: { other: "preserve" },
    });
    const writes: unknown[] = [];
    server.use(
      http.get("/api/accounts", () => HttpResponse.json({ accounts: [account] })),
      http.get("/api/settings", () => HttpResponse.json(settings)),
      http.put("/api/settings", async ({ request }) => {
        const body = SettingsUpdateRequestSchema.parse(await request.json());
        writes.push(body);
        settings = { ...settings, version: (settings.version ?? 0) + 1, additionalQuotaRoutingPolicies: body.additionalQuotaRoutingPolicies };
        return HttpResponse.json(settings);
      }),
    );

    window.history.pushState({}, "", "/accounts");
    renderWithProviders(<App />);
    const selector = await screen.findByRole("combobox", { name: "Spark routing policy" });
    expect(selector).toHaveTextContent("Default (Burn first)");
    await user.click(selector);
    await user.click(await screen.findByRole("option", { name: "Inherit" }));
    await waitFor(() => expect(selector).toHaveTextContent("Inherit"));
    await user.click(selector);
    await user.click(await screen.findByRole("option", { name: "Use default" }));
    await waitFor(() => expect(selector).toHaveTextContent("Default (Burn first)"));
    expect(writes).toEqual([
      { expectedVersion: 5, additionalQuotaRoutingPolicies: { other: "preserve", codex_spark: "inherit" } },
      { expectedVersion: 6, additionalQuotaRoutingPolicies: { other: "preserve" } },
    ]);
  });

  it("lets operators set, search, and clear an account alias", async () => {
    const user = userEvent.setup({ delay: null });

    window.history.pushState({}, "", "/accounts");
    renderWithProviders(<App />);

    expect(await screen.findByRole("heading", { name: "Accounts" })).toBeInTheDocument();
    await user.click(await screen.findByRole("button", { name: "Edit alias" }));
    const aliasInput = await screen.findByLabelText("Account alias");
    await user.clear(aliasInput);
    await user.type(aliasInput, "Personal Plus");
    await user.click(screen.getByRole("button", { name: "Save alias" }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Personal Plus" })).toBeInTheDocument();
    });

    await user.type(screen.getByPlaceholderText("Search accounts..."), "personal");
    expect(screen.getAllByText("Personal Plus").length).toBeGreaterThan(0);
    expect(screen.queryByText("secondary@example.com")).not.toBeInTheDocument();

    await user.click(await screen.findByRole("button", { name: "Edit alias" }));
    const aliasInputToClear = await screen.findByLabelText("Account alias");
    await user.clear(aliasInputToClear);
    await user.click(screen.getByRole("button", { name: "Save alias" }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "primary@example.com" })).toBeInTheDocument();
    });
  });
});
