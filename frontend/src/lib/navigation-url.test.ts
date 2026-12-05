import { describe, expect, it } from "vitest";

import { OauthStartResponseSchema } from "@/features/accounts/schemas";
import { LoginProviderSchema, OidcStartResponseSchema } from "@/features/auth/schemas";
import { RuntimeVersionSchema } from "@/features/runtime/schemas";

describe("dashboard navigation URLs", () => {
  it.each(["http", "https", "ftp"])("validates %s links at response boundaries", (scheme) => {
    const url = scheme + "://provider.example/start";
    const allowed = scheme !== "ftp";
    for (const schema of [
      OidcStartResponseSchema.shape.authorizationUrl, LoginProviderSchema.shape.loginUrl,
      RuntimeVersionSchema.shape.releaseUrl, OauthStartResponseSchema.shape.authorizationUrl,
      OauthStartResponseSchema.shape.verificationUrl, OauthStartResponseSchema.shape.callbackUrl,
    ]) {
      expect(schema.safeParse(url).success).toBe(allowed);
    }
  });

  it("accepts the dashboard provider route", () => {
    expect(LoginProviderSchema.shape.loginUrl.parse("/api/dashboard-auth/oidc/login/start")).toBe("/api/dashboard-auth/oidc/login/start");
  });
});
