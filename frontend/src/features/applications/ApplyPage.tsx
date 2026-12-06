import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { Button } from "@/components/common/Button";
import { ConfirmationDialog } from "@/components/common/ConfirmationDialog";
import { FileUpload } from "@/components/common/FileUpload";
import { LoadingSpinner } from "@/components/common/LoadingSpinner";
import { PageHeader } from "@/components/common/PageHeader";
import { Select } from "@/components/common/Select";
import { StatusBadge } from "@/components/common/StatusBadge";
import { ADDRESS_TYPES, documentStillProcessing, EDUCATION_TYPES, IDENTITY_TYPES, visibleApplicationStatus } from "@/constants/documents";
import { DocumentList } from "@/features/applications/DocumentList";
import { useApplicantSession } from "@/hooks/useApplicantSession";
import { AppShell } from "@/layouts/AppShell";
import { errorMessage, isUnauthorized } from "@/services/http";
import { createApplication, fetchHome, removeDocument, submitApplication, uploadDocument } from "@/services/records";
import { ProfileCard } from "@/features/applications/ProfileCard";
import type { DocumentRecord } from "@/types/records";

const homeKey = ["applicant", "home"] as const;

interface UploadPanelProps {
  title: string;
  options: { value: string; label: string }[];
  value: string;
  disabled: boolean;
  blockedMessage?: string;
  onType: (value: string) => void;
  onFile: (file: File) => void;
}

function UploadPanel({ title, options, value, disabled, blockedMessage, onType, onFile }: UploadPanelProps) {
  const blocked = Boolean(blockedMessage);
  return (
    <section className="rounded-xl bg-white p-5 ring-1 ring-line">
      <h2 className="text-sm font-semibold">{title}</h2>
      <div className="mt-4 space-y-4">
        <Select label="Document type" options={options} value={value} disabled={disabled || blocked} onChange={(event) => onType(event.target.value)} />
        <FileUpload label="File" disabled={disabled || blocked} onSelect={onFile} />
        {blockedMessage ? <p className="text-sm text-muted">{blockedMessage}</p> : null}
      </div>
    </section>
  );
}

export function ApplyPage() {
  const { signOut } = useApplicantSession();
  const client = useQueryClient();
  const home = useQuery({
    queryKey: homeKey,
    queryFn: fetchHome,
    refetchInterval: (query) => {
      const docs = query.state.data?.application?.documents ?? [];
      return docs.some((item) => documentStillProcessing(item.status)) ? 2000 : false;
    },
  });
  const [identityType, setIdentityType] = useState(IDENTITY_TYPES[0].value);
  const [addressType, setAddressType] = useState(ADDRESS_TYPES[0].value);
  const [educationType, setEducationType] = useState(EDUCATION_TYPES[0].value);
  const [uploadError, setUploadError] = useState("");
  const [pendingRemoval, setPendingRemoval] = useState<DocumentRecord | null>(null);

  const refresh = () => client.invalidateQueries({ queryKey: homeKey });
  const start = useMutation({ mutationFn: createApplication, onSuccess: () => void refresh() });
  const upload = useMutation({
    mutationFn: (input: { category: string; documentType: string; file: File }) =>
      uploadDocument(input.category, input.documentType, input.file),
    onSuccess: () => {
      setUploadError("");
      void refresh();
    },
    onError: (error: unknown) => setUploadError(errorMessage(error)),
  });
  const submit = useMutation({
    mutationFn: submitApplication,
    onSuccess: () => {
      setUploadError("");
      void refresh();
    },
    onError: (error: unknown) => setUploadError(errorMessage(error)),
  });
  const remove = useMutation({
    mutationFn: (documentId: string) => removeDocument(documentId),
    onSuccess: () => {
      setUploadError("");
      setPendingRemoval(null);
      void refresh();
    },
    onError: (error: unknown) => {
      setPendingRemoval(null);
      setUploadError(errorMessage(error));
    },
  });

  useEffect(() => {
    if (home.isError && isUnauthorized(home.error)) {
      signOut();
    }
  }, [home.error, home.isError, signOut]);

  const application = home.data?.application ?? null;
  const closed = application?.status === "APPROVED" || application?.status === "REJECTED";
  const submitted = Boolean(application?.submitted);
  const editing = Boolean(application) && !closed && !submitted;
  const waiting = application?.documents.some((item) => documentStillProcessing(item.status)) ?? false;
  const failed = application?.documents.some((item) => item.status === "FAILED") ?? false;

  function send(category: string, documentType: string, file: File) {
    setUploadError("");
    upload.mutate({ category, documentType, file });
  }

  return (
    <AppShell area="applicant" wide>
      <PageHeader
        eyebrow="Applicant"
        title="Documents"
        description="Upload identity, address, and education documents, then submit the application for an examiner."
        action={application ? <StatusBadge status={visibleApplicationStatus(application.status, application.submitted)} /> : null}
      />
      {home.isLoading ? (
        <div className="mt-8">
          <LoadingSpinner label="Loading your account" />
        </div>
      ) : null}
      {home.isError && !isUnauthorized(home.error) ? <p className="mt-8 text-sm text-danger">{errorMessage(home.error)}</p> : null}
      {home.data ? (
        <div className="mt-8 space-y-6">
          <ProfileCard user={home.data.user} />
          {application && closed ? (
            <p className="rounded-xl bg-white p-5 text-sm ring-1 ring-line">
              This application is {application.status.replaceAll("_", " ").toLowerCase()}. You can start another one when you are ready.
            </p>
          ) : null}
          {application && submitted && !closed ? (
            <p className="rounded-xl bg-white p-5 text-sm ring-1 ring-line">This application is with an examiner. You can follow it on the Application page.</p>
          ) : null}
          {!application || closed ? (
            <Button disabled={start.isPending} onClick={() => start.mutate()}>
              {application ? "Start a new application" : "Start application"}
            </Button>
          ) : editing ? (
            <div className="grid gap-4 lg:grid-cols-3">
              <UploadPanel
                title="Identity"
                options={IDENTITY_TYPES}
                value={identityType}
                disabled={upload.isPending}
                blockedMessage={application.documents.some((item) => item.category === "identity") ? "Remove the current identity document to upload a different one." : undefined}
                onType={setIdentityType}
                onFile={(file) => send("identity", identityType, file)}
              />
              <UploadPanel
                title="Address"
                options={ADDRESS_TYPES}
                value={addressType}
                disabled={upload.isPending}
                blockedMessage={application.documents.some((item) => item.category === "address") ? "Remove the current address document to upload a different one." : undefined}
                onType={setAddressType}
                onFile={(file) => send("address", addressType, file)}
              />
              <UploadPanel title="Education" options={EDUCATION_TYPES} value={educationType} disabled={upload.isPending} onType={setEducationType} onFile={(file) => send("education", educationType, file)} />
            </div>
          ) : null}
          {editing ? (
            <div className="rounded-xl bg-white p-5 ring-1 ring-line">
              <h2 className="text-sm font-semibold">Submit application</h2>
              <p className="mt-1 text-sm text-muted">
                {application && application.documents.length === 0
                  ? "Upload at least one document, then submit it for review."
                  : waiting
                    ? "Wait until each file finishes processing."
                    : failed
                      ? "Remove files that could not be read, then submit."
                      : "Ready files stay with you until you submit them."}
              </p>
              <Button className="mt-4" disabled={submit.isPending || waiting || failed || application?.documents.length === 0} onClick={() => submit.mutate()}>
                Submit application
              </Button>
            </div>
          ) : null}
          {start.isError ? <p className="text-sm text-danger">{errorMessage(start.error)}</p> : null}
          {uploadError ? <p className="text-sm text-danger">{uploadError}</p> : null}
          {application ? <DocumentList documents={application.documents} removable={editing} onRemove={setPendingRemoval} /> : null}
          <ConfirmationDialog
            open={pendingRemoval !== null}
            title="Remove this document?"
            description={pendingRemoval ? `${pendingRemoval.original_filename} will be deleted. You can upload another file afterwards.` : ""}
            confirmLabel="Remove"
            pending={remove.isPending}
            onConfirm={() => {
              if (pendingRemoval) {
                remove.mutate(pendingRemoval.id);
              }
            }}
            onOpenChange={(open) => {
              if (!open && !remove.isPending) {
                setPendingRemoval(null);
              }
            }}
          />
        </div>
      ) : null}
    </AppShell>
  );
}
