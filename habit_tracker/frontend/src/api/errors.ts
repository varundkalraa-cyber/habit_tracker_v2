import { ApiError } from "./client";

export interface ApiErrorBanner {
  title: string;
  message: string;
}

export function formatApiErrorBanner(
  error: unknown,
  fallbackMessage: string,
  fallbackTitle = "Request failed"
): ApiErrorBanner | null {
  if (!error) return null;
  if (error instanceof ApiError) {
    if (error.code === "DOMAIN_NAME_ALREADY_EXISTS") {
      return {
        title: "Duplicate Domain name",
        message: error.message,
      };
    }
    if (error.code === "DOMAIN_ARCHIVED") {
      return {
        title: "Domain is archived",
        message: error.message,
      };
    }
    if (error.status === 422) {
      return {
        title: "Validation error",
        message: error.message,
      };
    }
    return {
      title: fallbackTitle,
      message: error.message,
    };
  }
  return {
    title: fallbackTitle,
    message: fallbackMessage,
  };
}
