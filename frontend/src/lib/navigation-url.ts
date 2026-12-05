import { z } from "zod";

export const HttpUrlSchema = z.url({ protocol: /^https?$/ });

// Provider discovery also returns a root-relative dashboard route.
const dashboardPath = z.string().regex(/^\/(?![\\/])[^\s\\]*$/);
export const LoginUrlSchema = z.union([HttpUrlSchema, dashboardPath]);
