import { apiRequest } from "./client";
import type { TokenResponse, UserRegister, UserResponse } from "./types";

export function registerUser(payload: UserRegister): Promise<UserResponse> {
  return apiRequest<UserResponse>("/auth/register", {
    method: "POST",
    body: payload,
    skipAuth: true,
  });
}

export function loginUser(username: string, password: string): Promise<TokenResponse> {
  const formBody = new URLSearchParams();
  formBody.set("username", username);
  formBody.set("password", password);

  return apiRequest<TokenResponse>("/auth/login", {
    method: "POST",
    formBody,
    skipAuth: true,
  });
}

export function fetchCurrentUser(token?: string): Promise<UserResponse> {
  return apiRequest<UserResponse>("/auth/me", {
    method: "GET",
    token,
  });
}
