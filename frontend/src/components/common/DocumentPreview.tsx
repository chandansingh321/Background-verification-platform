interface DocumentPreviewProps {
  url: string;
  contentType: string;
  title: string;
}

export function DocumentPreview({ url, contentType, title }: DocumentPreviewProps) {
  if (contentType === "application/pdf") {
    return <iframe title={title} src={url} className="mt-3 h-80 w-full rounded-md border border-line bg-white" />;
  }
  return <img alt={title} src={url} className="mt-3 max-h-80 rounded-md border border-line" />;
}
