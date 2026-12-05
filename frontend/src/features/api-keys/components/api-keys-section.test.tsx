import { Suspense } from "react";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";

import { renderWithProviders } from "@/test/utils";
import { ApiKeysSection } from "./api-keys-section";

vi.mock("@/features/api-keys/components/api-key-create-dialog", () => new Promise(() => {}));

it("keeps settings visible while the create dialog loads", async () => {
  const user = userEvent.setup();
  renderWithProviders(
    <Suspense fallback={<p>Loading settings</p>}>
      <ApiKeysSection apiKeyAuthEnabled hideUpstreamQuotaFromApiKeys={false}
        onApiKeyAuthEnabledChange={vi.fn()} onHideUpstreamQuotaFromApiKeysChange={vi.fn()} />
    </Suspense>,
  );
  const create = await screen.findByRole("button", { name: "Create key" });
  await waitFor(() => expect(create).toBeEnabled());
  await user.click(create);
  expect(create).toBeVisible();
  expect(screen.queryByText("Loading settings")).not.toBeInTheDocument();
});
