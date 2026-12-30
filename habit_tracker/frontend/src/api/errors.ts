import { ApiError } from "./client";
import type { ApiErrorCode } from "./types";

export interface ApiErrorBanner {
  title: string;
  message: string;
}

const ERROR_TITLES: Partial<Record<ApiErrorCode, string>> = {
  DOMAIN_NAME_ALREADY_EXISTS: "Duplicate Domain name",
  PRIMARY_DOMAIN_LIMIT_REACHED: "Primary Domain limit reached",
  DOMAIN_ARCHIVED: "Domain is archived",
  TASK_INACTIVE: "Task is inactive",
  ONE_OFF_TASK_CANNOT_BE_DEACTIVATED: "One-off Task cannot be deactivated",
  CONCURRENT_MODIFICATION: "Concurrent update conflict",
  MVD_WEEKLY_LIMIT_EXHAUSTED: "Weekly MVD Limit exhausted",
  MVD_REASON_REQUIRED: "MVD Reason required",
  NO_ACTIVE_MVD_TASKS: "No active MVD Tasks",
  FUTURE_DATE_NOT_ALLOWED: "Future date not allowed",
  INVALID_TIMEZONE: "Invalid timezone",
  INVALID_DATE_RANGE: "Invalid date range",
  DOMAIN_NOT_FOUND: "Domain not found",
};

function getErrorTitle(code: string): string | undefined {
  return Object.prototype.hasOwnProperty.call(ERROR_TITLES, code)
    ? ERROR_TITLES[code as ApiErrorCode]
    : undefined;
}

export function formatApiErrorBanner(
  error: unknown,
  fallbackMessage: string,
  fallbackTitle = "Request failed"
): ApiErrorBanner | null {
  if (!error) return null;
  if (error instanceof ApiError) {
    const mappedTitle = getErrorTitle(error.code);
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
