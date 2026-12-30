export type DomainStatus = "WIN" | "LOSS" | "MVD";

export type ApiErrorCode =
  | "INVALID_CREDENTIALS"
  | "INVALID_TOKEN"
  | "TOKEN_EXPIRED"
  | "DOMAIN_NOT_FOUND"
  | "TASK_NOT_FOUND"
  | "USERNAME_ALREADY_EXISTS"
  | "DOMAIN_NAME_ALREADY_EXISTS"
  | "PRIMARY_DOMAIN_LIMIT_REACHED"
  | "DOMAIN_ARCHIVED"
  | "TASK_INACTIVE"
  | "ONE_OFF_TASK_CANNOT_BE_DEACTIVATED"
  | "CONCURRENT_MODIFICATION"
  | "MVD_WEEKLY_LIMIT_EXHAUSTED"
  | "MVD_REASON_REQUIRED"
  | "NO_ACTIVE_MVD_TASKS"
  | "FUTURE_DATE_NOT_ALLOWED"
  | "INVALID_TIMEZONE"
  | "INVALID_TASK_FOR_DOMAIN"
  | "INVALID_DATE_RANGE"
  | "INVALID_USERNAME"
  | "INVALID_PASSWORD"
  | "INVALID_FEEDBACK"
  | "INVALID_MVD_REASON"
  | "INVALID_DOMAIN_NAME"
  | "INVALID_DOMAIN_DESCRIPTION"
  | "INVALID_MINIMUM"
  | "INVALID_IS_PRIMARY"
  | "INVALID_TASK_DESCRIPTION"
  | "INVALID_IS_MVD"
  | "INVALID_IS_ACTIVE"
  | "INVALID_IS_RECURRING"
  | "VALIDATION_ERROR"
  | "UNKNOWN_ERROR";

export type ApiErrorCodeValue = ApiErrorCode | (string & {});

export interface ApiErrorEnvelope {
  code: ApiErrorCodeValue;
  detail: string | unknown[];
}

export interface UserResponse {
  user_id: number;
  email: string | null;
  display_name: string | null;
}

export interface DomainCreate {
  domain_name: string;
  description?: string | null;
  is_primary?: boolean;
  minimum: number;
}

export interface DomainUpdate {
  domain_name?: string;
  description?: string | null;
  is_primary?: boolean;
  minimum?: number;
}

export interface DomainResponse {
  domain_id: number;
  domain_name: string;
  description: string | null;
  is_primary: boolean;
  minimum: number;
  is_active: boolean;
  created_at: string;
  user_id: number;
}

export interface TaskCreate {
  description: string;
  is_mvd?: boolean;
  is_recurring?: boolean;
  active_from?: string | null;
}

export interface TaskUpdate {
  description?: string;
  is_mvd?: boolean;
  is_active?: boolean;
  is_recurring?: boolean;
}

export interface TaskResponse {
  task_id: number;
  description: string;
  is_mvd: boolean;
  is_active: boolean;
  is_recurring?: boolean;
  active_from?: string | null;
  created_at: string;
  domain_id: number;
  user_id: number;
}

export interface DayNotesUpsert {
  notes: string | null;
}

export interface DayResponse {
  user_id: number;
  date: string;
  notes: string | null;
  created_at: string;
}

export interface DailyLogUpsert {
  completed: boolean;
  feedback?: string | null;
}

export interface DailyLogResponse {
  task_id: number;
  user_id: number;
  date: string;
  completed: boolean;
  feedback: string | null;
}

export interface InlineTaskLog {
  task_id: number;
  completed: boolean;
  feedback?: string | null;
}

export interface DomainGradeRequest {
  mvd_status?: boolean;
  mvd_reason?: string | null;
  tasks?: InlineTaskLog[] | null;
}

export interface DomainResultResponse {
  domain_id: number;
  user_id: number;
  date: string;
  status: DomainStatus;
  mvd_reason: string | null;
}

export interface DomainAnalyticsResponse {
  domain_id: number;
  current_streak: number;
  misses: number;
  misses_in_week: number;
  mvd_in_week: number;
  weekly_misses: number;
  weekly_mvd: number;
  window_reset: boolean;
  consecutive_mvd_warning: boolean;
  remaining_mvd_this_week: number;
  graded_today: boolean;
  evaluation_cutoff: string;
}

export interface DayTaskView {
  task_id: number;
  description: string;
  is_mvd: boolean;
  is_active: boolean;
  is_recurring?: boolean;
  completed: boolean | null;
  feedback: string | null;
}

export interface DayDomainView {
  domain_id: number;
  domain_name: string;
  description: string | null;
  is_primary: boolean;
  minimum: number;
  is_active: boolean;
  result: DomainResultResponse | null;
  tasks: DayTaskView[];
}

export interface DayDetailResponse {
  date: string;
  notes: string | null;
  domains: DayDomainView[];
}

export interface DashboardDomainItem {
  domain_id: number;
  domain_name: string;
  description: string | null;
  is_primary: boolean;
  minimum: number;
  graded_today: boolean;
  today_status: DomainStatus | null;
  today_mvd_reason: string | null;
  analytics: DomainAnalyticsResponse;
}

export interface DashboardResponse {
  as_of: string;
  primary_domains: DashboardDomainItem[];
  secondary_domains: DashboardDomainItem[];
}
