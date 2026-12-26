import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";

import { ApiError } from "./api";

/** Switch to the signed-out view and drop everything the previous user could see. */
export function endSession(client: QueryClient): void {
  // Update "me" in place: removing it would leave the screen subscribed to a dead query.
  client.setQueryData(["me"], null);
  client.removeQueries({ predicate: (query) => query.queryKey[0] !== "me" });
}

export function createQueryClient(): QueryClient {
  // Any request refused with 401 means the session is gone.
  const onError = (error: Error) => {
    if (error instanceof ApiError && error.status === 401 && client.getQueryData(["me"])) {
      endSession(client);
    }
  };
  const client: QueryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
  });
  return client;
}
