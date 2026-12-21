import { apiRequest } from "./client";
import type { UserResponse } from "./types";

export function fetchCurrentUser(token?: string): Promise<UserResponse> {
  return apiRequest<UserResponse>("/auth/me", {
    method: "GET",
    token,
  });
}
