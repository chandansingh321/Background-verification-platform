import { Button } from "@/components/common/Button";
import { LoadingSpinner } from "@/components/common/LoadingSpinner";
import { StatusBadge } from "@/components/common/StatusBadge";
import { useHealth } from "@/hooks/useHealth";
import { AppShell } from "@/layouts/AppShell";
import type { DependencyStatus } from "@/types/health";

interface CheckRowProps {
  label: string;
  status: DependencyStatus;
}

function CheckRow({ label, status }: CheckRowProps) {
  return (
    <div className="flex items-center justify-between gap-4 py-3">
      <dt className="font-medium">{label}</dt>
      <dd>
        <StatusBadge status={status} />
      </dd>
    </div>
  );
}

export function HomePage() {
  const { state, reload } = useHealth();
  const isLoading = state.status === "loading";

  return (
    <AppShell area="public">
      <section className="max-w-2xl">
        <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">Platform status</h1>
        <p className="mt-3 max-w-xl text-base leading-relaxed text-muted">
          Confirms the API process is running and MongoDB can be reached.
        </p>
      </section>

      <section className="mt-8 max-w-2xl rounded-xl border border-line bg-white p-5 sm:p-6" aria-live="polite">
        {state.status === "loading" ? <LoadingSpinner label="Checking services" /> : null}

        {state.status === "error" ? (
          <p className="text-danger" role="alert">
            {state.message}
          </p>
        ) : null}

        {state.status === "ready" ? (
          <div>
            <p className="text-sm text-muted">
              {state.report.service} · {state.report.environment} ·{" "}
              {state.report.status === "ok" ? "All checks passed" : "MongoDB needs attention"}
            </p>
            <dl className="mt-2 divide-y divide-line">
              <CheckRow label="API" status={state.report.checks.api} />
              <CheckRow label="MongoDB" status={state.report.checks.mongodb} />
            </dl>
          </div>
        ) : null}

        <div className="mt-6">
          <Button onClick={reload} disabled={isLoading}>
            Check again
          </Button>
        </div>
      </section>
    </AppShell>
  );
}
