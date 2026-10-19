import type { PlanName, WeddingStatus } from "@/types/api";
import { cn } from "@/lib/utils";

const base = "inline-block rounded-full px-2.5 py-0.5 text-xs font-medium";

const statusStyles: Record<WeddingStatus, { label: string; className: string }> = {
  draft: { label: "Draft", className: "bg-neutral-soft text-neutral-text" },
  published: { label: "Published", className: "bg-success-soft text-success" },
  archived: { label: "Archived", className: "bg-danger-soft text-danger" },
};

const planStyles: Record<PlanName, { label: string; className: string }> = {
  normal: { label: "Normal", className: "bg-primary-soft text-primary" },
  pro: { label: "Pro", className: "bg-gold-soft text-gold" },
};

export function StatusBadge({ status }: { status: WeddingStatus }) {
  const { label, className } = statusStyles[status];
  return <span className={cn(base, className)}>{label}</span>;
}

export function PlanBadge({ plan }: { plan: PlanName }) {
  const { label, className } = planStyles[plan];
  return <span className={cn(base, className)}>{label}</span>;
}
