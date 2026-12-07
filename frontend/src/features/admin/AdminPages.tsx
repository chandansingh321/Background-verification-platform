import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, Navigate, useNavigate, useParams } from "react-router";

import { AuthScreen } from "@/layouts/AuthScreen";

import { Button } from "@/components/common/Button";
import { PageHeader } from "@/components/common/PageHeader";
import { ConfirmationDialog } from "@/components/common/ConfirmationDialog";
import { DocumentPreview } from "@/components/common/DocumentPreview";
import { LoadingSpinner } from "@/components/common/LoadingSpinner";
import { Pagination } from "@/components/common/Pagination";
import { SearchInput } from "@/components/common/SearchInput";
import { Select } from "@/components/common/Select";
import { StatusBadge } from "@/components/common/StatusBadge";
import { PasswordField } from "@/components/ui/PasswordField";
import { TextField } from "@/components/ui/TextField";
import { APPLICATION_STATUSES, DOCUMENT_STATUSES } from "@/constants/documents";
import { AppShell } from "@/layouts/AppShell";
import { loginSchema, type LoginFormValues } from "@/schemas/forms";
import { errorMessage } from "@/services/http";
import {
  decideApplication,
  decideDocument,
  fetchApplication,
  fetchApplications,
  fetchPreviewUrl,
  fetchSummary,
  loginAdmin,
} from "@/services/records";

export function AdminLoginPage() {
  const navigate = useNavigate();
  const form = useForm<LoginFormValues>({ resolver: zodResolver(loginSchema) });

  async function onSubmit(values: LoginFormValues) {
    try {
      const result = await loginAdmin(values.email, values.password);
      localStorage.setItem("adminToken", result.access_token);
      localStorage.setItem("adminName", result.name);
      await navigate("/admin");
    } catch (error: unknown) {
      form.setError("root", { message: errorMessage(error) });
    }
  }

  if (localStorage.getItem("adminToken")) {
    return <Navigate to="/admin" replace />;
  }

  return (
    <AuthScreen
      eyebrow="Examiner"
      title="Review desk"
      description="Sign in with the account issued to you. Examiner registration is not available."
      points={[
        "Open an application and read the extracted fields.",
        "Preview the original file before you decide.",
        "Verify or reject each document, then record the final decision.",
      ]}
    >
      <h2 className="text-xl font-semibold tracking-tight">Examiner sign in</h2>
      <p className="mt-1 text-sm text-muted">Use the email and password provided for this desk.</p>
      <form className="mt-6 space-y-4" onSubmit={form.handleSubmit(onSubmit)} noValidate>
        <TextField label="Email" type="email" autoComplete="username" {...form.register("email")} error={form.formState.errors.email?.message} />
        <PasswordField label="Password" autoComplete="current-password" {...form.register("password")} error={form.formState.errors.password?.message} />
        {form.formState.errors.root ? <p className="text-sm text-danger">{form.formState.errors.root.message}</p> : null}
        <Button className="w-full" type="submit" disabled={form.formState.isSubmitting}>
          Sign in
        </Button>
      </form>
      <p className="mt-6 text-sm text-muted">
        <Link className="font-medium text-accent" to="/login">
          Applicant sign in
        </Link>
      </p>
    </AuthScreen>
  );
}

function requireToken(): string | null {
  return localStorage.getItem("adminToken");
}

export function DashboardPage() {
  const signedIn = Boolean(requireToken());
  const summary = useQuery({ queryKey: ["admin", "summary"], queryFn: fetchSummary, enabled: signedIn });
  if (!signedIn) {
    return <Navigate to="/admin/login" replace />;
  }
  return (
    <AppShell area="examiner" wide>
      <PageHeader
        eyebrow="Examiner"
        title="Overview"
        description="Counts update as documents move through review."
        action={
          <Link className="text-sm font-medium text-accent" to="/admin/applications">
            Review applications
          </Link>
        }
      />
      {summary.isLoading ? <div className="mt-8"><LoadingSpinner label="Loading overview" /></div> : null}
      {summary.isError ? <p className="mt-8 text-danger">{errorMessage(summary.error)}</p> : null}
      {summary.data ? (
        <div className="mt-8 grid gap-4 sm:grid-cols-2">
          <CountCard title="Applications" counts={summary.data.applications} />
          <CountCard title="Documents" counts={summary.data.documents} />
        </div>
      ) : null}
    </AppShell>
  );
}

interface CountCardProps {
  title: string;
  counts: Record<string, number>;
}

function CountCard({ title, counts }: CountCardProps) {
  const entries = Object.entries(counts);
  return (
    <section className="rounded-xl bg-white p-5 ring-1 ring-line">
      <h2 className="font-semibold">{title}</h2>
      {entries.length === 0 ? <p className="mt-3 text-sm text-muted">Nothing here yet.</p> : null}
      <ul className="mt-3 space-y-2">
        {entries.map(([status, count]) => (
          <li key={status} className="flex items-center justify-between gap-3">
            <StatusBadge status={status} />
            <span className="text-sm">{count}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function ApplicationsPage() {
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [documentStatus, setDocumentStatus] = useState("");
  const [page, setPage] = useState(1);
  const signedIn = Boolean(requireToken());
  const query = useQuery({
    queryKey: ["admin", "applications", q, status, documentStatus, page],
    queryFn: () => fetchApplications({ q, status, document_status: documentStatus, page }),
    enabled: signedIn,
  });
  if (!signedIn) {
    return <Navigate to="/admin/login" replace />;
  }
  return (
    <AppShell area="examiner" wide>
      <PageHeader eyebrow="Examiner" title="Applications" description="Search by name, email, or phone, then open a file to review it." />
      <div className="mt-6 grid gap-3 sm:grid-cols-3">
        <SearchInput value={q} placeholder="Search name, email, or phone" onChange={(value) => { setQ(value); setPage(1); }} />
        <Select label="Application status" value={status} options={[{ value: "", label: "All statuses" }, ...APPLICATION_STATUSES.map((item) => ({ value: item, label: item.replaceAll("_", " ") }))]} onChange={(event) => { setStatus(event.target.value); setPage(1); }} />
        <Select label="Document status" value={documentStatus} options={[{ value: "", label: "All document statuses" }, ...DOCUMENT_STATUSES.map((item) => ({ value: item, label: item.replaceAll("_", " ") }))]} onChange={(event) => { setDocumentStatus(event.target.value); setPage(1); }} />
      </div>
      {query.isLoading ? <div className="mt-8"><LoadingSpinner label="Loading applications" /></div> : null}
      {query.isError ? <p className="mt-8 text-danger">{errorMessage(query.error)}</p> : null}
      {query.data && query.data.items.length === 0 ? <p className="mt-8 text-muted">No applications match these filters.</p> : null}
      {query.data && query.data.items.length > 0 ? (
        <div className="mt-6 overflow-x-auto rounded-xl bg-white ring-1 ring-line">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <thead className="border-b border-line text-muted">
              <tr>
                <th className="px-4 py-3 font-medium">Applicant</th>
                <th className="px-4 py-3 font-medium">Phone</th>
                <th className="px-4 py-3 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {query.data.items.map((item) => (
                <tr
                  key={item.id}
                  className="cursor-pointer border-b border-line last:border-0 hover:bg-paper"
                  onClick={() => void navigate(`/admin/applications/${item.id}`)}
                >
                  <td className="px-4 py-3">
                    <Link className="font-medium text-accent" to={`/admin/applications/${item.id}`} onClick={(event) => event.stopPropagation()}>
                      {item.first_name} {item.last_name}
                    </Link>
                    <div className="text-muted">{item.email}</div>
                  </td>
                  <td className="px-4 py-3">{item.phone}</td>
                  <td className="px-4 py-3"><StatusBadge status={item.submitted ? item.status : item.status === "SUBMITTED" ? "NOT_SUBMITTED" : item.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      {query.data ? (
        <div className="mt-4">
          <Pagination page={query.data.page} pageSize={query.data.page_size} total={query.data.total} onPage={setPage} />
        </div>
      ) : null}
    </AppShell>
  );
}

export function ApplicationDetailPage() {
  const { applicationId = "" } = useParams();
  const client = useQueryClient();
  const [comment, setComment] = useState("");
  const [previews, setPreviews] = useState<Record<string, string>>({});
  const [loadingPreviewId, setLoadingPreviewId] = useState<string | null>(null);
  const [confirmReject, setConfirmReject] = useState(false);
  const [actionError, setActionError] = useState("");
  const signedIn = Boolean(requireToken());
  const detail = useQuery({
    queryKey: ["admin", "application", applicationId],
    queryFn: () => fetchApplication(applicationId),
    enabled: signedIn && applicationId.length > 0,
  });
  const refresh = async () => {
    await client.invalidateQueries({ queryKey: ["admin", "application", applicationId] });
    await client.invalidateQueries({ queryKey: ["admin", "summary"] });
  };
  const documentDecision = useMutation({
    mutationFn: (input: { id: string; decision: "approve" | "reject"; comment: string }) =>
      decideDocument(input.id, input.decision, input.comment),
    onSuccess: () => void refresh(),
  });
  const applicationDecision = useMutation({
    mutationFn: (decision: "approve" | "reject") => decideApplication(applicationId, decision, comment),
    onSuccess: () => void refresh(),
  });

  if (!signedIn) {
    return <Navigate to="/admin/login" replace />;
  }
  if (detail.isLoading) {
    return <AppShell area="examiner"><LoadingSpinner label="Loading application" /></AppShell>;
  }
  if (detail.isError || !detail.data) {
    return <AppShell area="examiner"><p className="text-danger">{errorMessage(detail.error)}</p></AppShell>;
  }
  const application = detail.data;

  async function run(action: () => Promise<unknown>) {
    setActionError("");
    try {
      await action();
    } catch (error: unknown) {
      setActionError(errorMessage(error));
    }
  }

  async function togglePreview(documentId: string) {
    if (previews[documentId]) {
      setPreviews((current) => {
        const next = { ...current };
        delete next[documentId];
        return next;
      });
      return;
    }
    setLoadingPreviewId(documentId);
    try {
      await run(async () => {
        const url = await fetchPreviewUrl(documentId);
        setPreviews((current) => ({ ...current, [documentId]: url }));
      });
    } finally {
      setLoadingPreviewId((current) => (current === documentId ? null : current));
    }
  }

  return (
    <AppShell area="examiner" wide>
      <Link className="text-sm text-accent" to="/admin/applications">Back to applications</Link>
      <div className="mt-4 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">
            {application.first_name} {application.last_name}
          </h1>
          <p className="mt-1 text-sm text-muted">{application.email} · {application.phone}</p>
        </div>
        <StatusBadge status={application.submitted ? application.status : application.status === "SUBMITTED" ? "NOT_SUBMITTED" : application.status} />
      </div>
      {application.submitted ? null : (
        <p className="mt-4 rounded-xl bg-white p-4 text-sm ring-1 ring-line">
          The applicant has not submitted this application. The uploaded files are listed below. Decisions open after they submit.
        </p>
      )}
      <div className="mt-8 space-y-4">
        {application.documents.map((document) => (
          <article key={document.id} className="rounded-xl bg-white p-5 ring-1 ring-line">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-semibold">{document.original_filename}</h2>
                <p className="text-sm text-muted">{document.category} · {document.document_type.replaceAll("_", " ")}</p>
              </div>
              <StatusBadge status={document.status} />
            </div>
            {document.failure_reason ? <p className="mt-3 text-sm text-danger">Processing error: {document.failure_reason}</p> : null}
            {document.extracted_fields && Object.keys(document.extracted_fields).length > 0 ? (
              <dl className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
                {Object.entries(document.extracted_fields).map(([key, value]) => (
                  <div key={key}>
                    <dt className="text-muted">{key.replaceAll("_", " ")}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
            ) : null}
            {document.validation?.findings?.length ? (
              <ul className="mt-4 space-y-1 text-sm">
                {document.validation.findings.map((finding) => (
                  <li key={finding.code}>{finding.message}</li>
                ))}
              </ul>
            ) : null}
            {document.ai ? <p className="mt-4 text-sm text-muted">{document.ai.summary}</p> : null}
            {document.examiner_comment ? <p className="mt-3 text-sm">Examiner note: {document.examiner_comment}</p> : null}
            <div className="mt-4 flex flex-wrap gap-2">
              <Button
                className="bg-white text-ink ring-1 ring-line hover:bg-paper"
                disabled={loadingPreviewId === document.id}
                onClick={() => void togglePreview(document.id)}
              >
                {loadingPreviewId === document.id ? "Loading..." : previews[document.id] ? "Unpreview" : "Preview"}
              </Button>
              <Button disabled={!application.submitted} onClick={() => void run(() => documentDecision.mutateAsync({ id: document.id, decision: "approve", comment }))}>
                Verify
              </Button>
              <Button
                className="bg-danger hover:bg-danger/90"
                disabled={!application.submitted}
                onClick={() => void run(() => documentDecision.mutateAsync({ id: document.id, decision: "reject", comment: comment || "Rejected by examiner" }))}
              >
                Reject document
              </Button>
            </div>
            {previews[document.id] ? (
              <DocumentPreview url={previews[document.id]} contentType={document.content_type} title={document.original_filename} />
            ) : null}
          </article>
        ))}
      </div>
      <section className="mt-8 rounded-xl bg-white p-5 ring-1 ring-line">
        <h2 className="font-semibold">Final decision</h2>
        <p className="mt-1 text-sm text-muted">Review every document first. Automation cannot approve or reject the application.</p>
        <label className="mt-4 block text-sm font-medium">
          Comment
          <textarea
            value={comment}
            onChange={(event) => setComment(event.target.value)}
            className="mt-1 min-h-24 w-full rounded-md border border-line px-3 py-2"
          />
        </label>
        {actionError ? <p className="mt-3 text-sm text-danger">{actionError}</p> : null}
        {application.decision_comment ? <p className="mt-3 text-sm">Decision: {application.decision_comment}</p> : null}
        <div className="mt-4 flex flex-wrap gap-2">
          <Button disabled={!application.submitted} onClick={() => void run(() => applicationDecision.mutateAsync("approve"))}>Approve application</Button>
          <Button className="bg-danger hover:bg-danger/90" disabled={!application.submitted} onClick={() => setConfirmReject(true)}>Reject application</Button>
        </div>
      </section>
      {application.audits && application.audits.length > 0 ? (
        <section className="mt-6">
          <h2 className="font-semibold">History</h2>
          <ul className="mt-3 space-y-2 text-sm">
            {application.audits.map((audit) => (
              <li key={`${audit.action}-${audit.created_at}`} className="rounded-lg bg-white px-4 py-3 ring-1 ring-line">
                <span className="font-medium">{audit.action.replaceAll("_", " ")}</span>
                <span className="text-muted"> · {audit.actor_email}</span>
                {audit.comment ? <p>{audit.comment}</p> : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <ConfirmationDialog
        open={confirmReject}
        title="Reject this application?"
        description="The applicant will see the application as rejected. Add the reason in the comment box first."
        confirmLabel="Reject application"
        pending={applicationDecision.isPending}
        onOpenChange={setConfirmReject}
        onConfirm={() => {
          setConfirmReject(false);
          void run(() => applicationDecision.mutateAsync("reject"));
        }}
      />
    </AppShell>
  );
}
