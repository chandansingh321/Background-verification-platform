import { documentTypeLabel } from "@/constants/documents";
import { StatusBadge } from "@/components/common/StatusBadge";
import type { DocumentRecord } from "@/types/records";

interface DocumentListProps {
  documents: DocumentRecord[];
  removable: boolean;
  onRemove: (document: DocumentRecord) => void;
}

export function DocumentList({ documents, removable, onRemove }: DocumentListProps) {
  if (documents.length === 0) {
    return null;
  }
  return (
    <ul className="space-y-2">
      {documents.map((document) => (
        <li key={document.id} className="flex items-center justify-between gap-3 rounded-xl bg-white px-4 py-3 ring-1 ring-line">
          <span className="min-w-0 text-sm">
            <span className="block truncate font-medium">{document.original_filename}</span>
            <span className="mt-0.5 block text-muted">
              {document.category} · {documentTypeLabel(document.document_type)}
            </span>
            {document.status === "FAILED" && document.failure_reason ? (
              <span className="mt-1 block text-xs text-danger">{document.failure_reason}</span>
            ) : null}
          </span>
          <span className="flex shrink-0 items-center gap-3">
            <StatusBadge status={document.status} />
            {removable ? (
              <button type="button" className="text-sm font-medium text-danger" onClick={() => onRemove(document)}>
                Remove
              </button>
            ) : null}
          </span>
        </li>
      ))}
    </ul>
  );
}
