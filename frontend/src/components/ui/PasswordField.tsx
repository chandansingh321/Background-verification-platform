import { useState, type InputHTMLAttributes } from "react";

interface PasswordFieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type"> {
  label: string;
  error?: string;
}

export function PasswordField({ label, error, id, ...props }: PasswordFieldProps) {
  const [visible, setVisible] = useState(false);
  const fieldId = id ?? props.name;

  return (
    <label className="block" htmlFor={fieldId}>
      <span className="text-sm font-medium">{label}</span>
      <span className="relative mt-1.5 block">
        <input
          id={fieldId}
          type={visible ? "text" : "password"}
          className="w-full rounded-md border border-line bg-white px-3 py-2.5 pr-16 text-sm outline-none transition focus:border-accent focus:ring-2 focus:ring-accent/15"
          {...props}
        />
        <button
          type="button"
          className="absolute inset-y-0 right-2 text-xs font-medium text-accent"
          aria-pressed={visible}
          onClick={() => setVisible((current) => !current)}
        >
          {visible ? "Hide" : "Show"}
        </button>
      </span>
      {error ? <span className="mt-1 block text-sm text-danger">{error}</span> : null}
    </label>
  );
}
