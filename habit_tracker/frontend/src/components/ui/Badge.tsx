import type { ReactNode } from "react";
import type { DomainStatus } from "../../api/types";

export type BadgeVariant =
  | "win"
  | "mvd"
  | "loss"
  | "warning"
  | "archived"
  | "inactive"
  | "primary"
  | "neutral";

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  win: "border-emerald-500/30 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300",
  mvd: "border-amber-500/30 bg-amber-500/15 text-amber-800 dark:text-amber-300",
  loss: "border-rose-500/30 bg-rose-500/15 text-rose-700 dark:text-rose-300",
  warning: "border-orange-500/40 bg-orange-500/15 text-orange-800 dark:text-orange-300",
  archived: "border-slate-400/40 bg-slate-200/80 text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400",
  inactive: "border-slate-400/40 bg-slate-200/70 text-slate-600 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-400",
  primary: "border-sky-500/30 bg-sky-500/15 text-sky-700 dark:text-sky-300",
  neutral: "border-slate-300 bg-slate-100 text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300",
};

export interface BadgeProps {
  variant?: BadgeVariant;
  className?: string;
  children: ReactNode;
}

export function Badge({ variant = "neutral", className = "", children }: BadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold tracking-wide ${VARIANT_CLASSES[variant]} ${className}`}
    >
      {children}
    </span>
  );
}

const STATUS_TO_VARIANT: Record<DomainStatus, BadgeVariant> = {
  WIN: "win",
  MVD: "mvd",
  LOSS: "loss",
};

export function StatusBadge({ status }: { status: DomainStatus | null }) {
  if (!status) {
    return <Badge variant="neutral">Ungraded</Badge>;
  }
  return <Badge variant={STATUS_TO_VARIANT[status]}>{status}</Badge>;
}
