import { AlertCircle, AlertTriangle, CheckCircle2, Info } from "lucide-react";
import type { ReactNode } from "react";

export type BannerTone = "error" | "warning" | "info" | "success";

const TONE_CLASSES: Record<BannerTone, string> = {
  error:
    "border-rose-500/40 bg-rose-500/10 text-rose-800 dark:text-rose-200",
  warning:
    "border-amber-500/40 bg-amber-500/10 text-amber-900 dark:text-amber-200",
  info:
    "border-sky-500/40 bg-sky-500/10 text-sky-900 dark:text-sky-200",
  success:
    "border-emerald-500/40 bg-emerald-500/10 text-emerald-900 dark:text-emerald-200",
};

const TONE_ICONS = {
  error: AlertCircle,
  warning: AlertTriangle,
  info: Info,
  success: CheckCircle2,
};

export interface BannerProps {
  tone?: BannerTone;
  title?: string;
  children: ReactNode;
  className?: string;
}

export function Banner({ tone = "info", title, children, className = "" }: BannerProps) {
  const Icon = TONE_ICONS[tone];
  return (
    <div
      role={tone === "error" || tone === "warning" ? "alert" : "status"}
      className={`flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-sm ${TONE_CLASSES[tone]} ${className}`}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <div className="min-w-0 flex-1">
        {title ? <p className="font-semibold">{title}</p> : null}
        <div>{children}</div>
      </div>
    </div>
  );
}
