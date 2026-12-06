import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link } from "react-router";

import { LoadingSpinner } from "@/components/common/LoadingSpinner";
import { PageHeader } from "@/components/common/PageHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { documentStillProcessing, visibleApplicationStatus } from "@/constants/documents";
import { ProfileCard } from "@/features/applications/ProfileCard";
import { useApplicantSession } from "@/hooks/useApplicantSession";
import { AppShell } from "@/layouts/AppShell";
import { errorMessage, isUnauthorized } from "@/services/http";
import { fetchHome } from "@/services/records";

export function ApplicationPage() {
  const { signOut } = useApplicantSession();
  const home = useQuery({
    queryKey: ["applicant", "home"],
    queryFn: fetchHome,
    refetchInterval: (query) => {
      const docs = query.state.data?.application?.documents ?? [];
      return docs.some((item) => documentStillProcessing(item.status)) ? 2000 : false;
    },
  });

  useEffect(() => {
    if (home.isError && isUnauthorized(home.error)) {
      signOut();
    }
  }, [home.error, home.isError, signOut]);

  const application = home.data?.application;

  return (
    <AppShell area="applicant">
      <PageHeader
        eyebrow="Applicant"
        title="Application"
        description="Status updates appear here after an examiner reviews your documents."
        action={application ? <StatusBadge status={visibleApplicationStatus(application.status, application.submitted)} /> : null}
      />
      {home.isLoading ? (
        <div className="mt-8">
          <LoadingSpinner label="Loading your application" />
        </div>
      ) : null}
      {home.isError && !isUnauthorized(home.error) ? <p className="mt-8 text-sm text-danger">{errorMessage(home.error)}</p> : null}
      {home.data ? (
        <div className="mt-8 space-y-6">
          <ProfileCard user={home.data.user} />
          {application ? (
            <ul className="space-y-2">
              {application.documents.map((document) => (
                <li key={document.id} className="flex items-center justify-between gap-3 rounded-xl bg-white px-4 py-3 ring-1 ring-line">
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-medium">{document.original_filename}</span>
                    {document.status === "FAILED" && document.failure_reason ? (
                      <span className="mt-1 block text-xs text-danger">{document.failure_reason}</span>
                    ) : null}
                  </span>
                  <StatusBadge status={document.status} />
                </li>
              ))}
              {application.documents.length === 0 ? <li className="text-sm text-muted">No documents uploaded yet.</li> : null}
            </ul>
          ) : (
            <div className="rounded-xl bg-white p-5 ring-1 ring-line">
              <p className="text-sm text-muted">You have not started an application.</p>
              <Link className="mt-3 inline-block text-sm font-medium text-accent" to="/">
                Go to documents
              </Link>
            </div>
          )}
          {application?.decision_comment ? <p className="text-sm">Decision: {application.decision_comment}</p> : null}
        </div>
      ) : null}
    </AppShell>
  );
}
