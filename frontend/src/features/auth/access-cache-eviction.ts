import type { QueryClient } from "@tanstack/react-query";

import { useAuthStore } from "@/features/auth/hooks/use-auth";
import { queryClient as defaultQueryClient } from "@/lib/query-client";

export function installAccessCacheEviction(client: QueryClient = defaultQueryClient): () => void {
  return useAuthStore.subscribe((state, previous) => {
    if (
      state.user?.id !== previous.user?.id ||
      state.role !== previous.role ||
      (previous.authenticated && !state.authenticated) ||
      (previous.canWrite && !state.canWrite) ||
      previous.permissions.some((permission) => !state.permissions.includes(permission))
    ) {
      client.clear();
    }
  });
}
