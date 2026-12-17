import { ApiError } from "./client";

export interface ApiErrorBanner {
  title: string;
  message: string;
}

const ERROR_TITLES: Record<string, string> = {
  DOMAIN_NAME_ALREADY_EXISTS: "Duplicate Domain name",
  DOMAIN_ARCHIVED: "Domain is archived",
  TASK_INACTIVE: "Task is inactive",
  CONCURRENT_MODIFICATION: "Concurrent update conflict",
  MVD_WEEKLY_LIMIT_EXHAUSTED: "Weekly MVD Limit exhausted",
  MVD_REASON_REQUIRED: "MVD Reason required",
  NO_ACTIVE_MVD_TASKS: "No active MVD Tasks",
  FUTURE_DATE_NOT_ALLOWED: "Future date not allowed",
};

export function formatApiErrorBanner(
  error: unknown,
  fallbackMessage: string,
  fallbackTitle = "Request failed"
): ApiErrorBanner | null {
  if (!error) return null;
  if (error instanceof ApiError) {
    const mappedTitle = ERROR_TITLES[error.code];
    if (mappedTitle) {
      return {
        title: mappedTitle,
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
