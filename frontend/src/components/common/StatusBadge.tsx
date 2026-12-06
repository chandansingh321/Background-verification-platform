interface StatusBadgeProps {
  status: string;
}

function tone(status: string): string {
  if (status === "ok" || status === "APPROVED" || status === "VERIFIED") {
    return "bg-ok/15 text-ok";
  }
  if (status === "unavailable" || status === "REJECTED" || status === "FAILED") {
    return "bg-danger/10 text-danger";
  }
  if (status === "NEEDS_REVIEW" || status === "UNDER_REVIEW") {
    return "bg-accent/10 text-accent";
  }
  if (status === "READY") {
    return "bg-ok/15 text-ok";
  }
  return "bg-line text-ink";
}

function label(status: string): string {
  if (status === "ok") {
    return "Available";
  }
  if (status === "unavailable") {
    return "Unavailable";
  }
  if (status === "NOT_SUBMITTED") {
    return "Not submitted";
  }
  if (status === "READY") {
    return "Ready";
  }
  return status.replaceAll("_", " ");
}

export function StatusBadge({ status }: StatusBadgeProps) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-1 text-sm font-medium ${tone(status)}`}>
      {label(status)}
    </span>
  );
}
