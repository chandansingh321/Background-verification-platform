import type { ReactNode } from "react";
import { Link } from "react-router";

interface AuthScreenProps {
  eyebrow: string;
  title: string;
  description: string;
  points: string[];
  children: ReactNode;
}

interface MarkProps {
  light?: boolean;
}

function Mark({ light = false }: MarkProps) {
  return (
    <span className="flex items-center gap-2.5">
      <span className={`grid h-9 w-9 place-items-center rounded-md text-sm font-semibold ${light ? "bg-white text-ink" : "bg-accent text-white"}`}>
        DV
      </span>
      <span className={`text-sm font-semibold tracking-tight ${light ? "text-white" : "text-ink"}`}>Document verification</span>
    </span>
  );
}

export function AuthScreen({ eyebrow, title, description, points, children }: AuthScreenProps) {
  return (
    <div className="min-h-svh bg-paper lg:grid lg:grid-cols-2">
      <aside className="hidden flex-col justify-between bg-ink px-14 py-16 text-white lg:flex">
        <Mark light />
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-white/55">{eyebrow}</p>
          <h1 className="mt-3 max-w-md text-4xl font-semibold tracking-tight">{title}</h1>
          <p className="mt-4 max-w-md text-sm leading-6 text-white/75">{description}</p>
          <ul className="mt-8 space-y-3 text-sm text-white/80">
            {points.map((point) => (
              <li key={point} className="flex gap-3">
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-white/70" />
                <span>{point}</span>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-xs text-white/45">Examiner decisions stay with a person. Automation only prepares the file.</p>
      </aside>
      <div className="flex min-h-svh flex-col">
        <header className="border-b border-line bg-white px-5 py-4 lg:hidden">
          <Link to="/login">
            <Mark />
          </Link>
        </header>
        <main className="flex flex-1 items-center px-5 py-10 sm:px-10">
          <div className="mx-auto w-full max-w-md rounded-2xl bg-white p-6 shadow-sm ring-1 ring-line sm:p-8">{children}</div>
        </main>
      </div>
    </div>
  );
}
