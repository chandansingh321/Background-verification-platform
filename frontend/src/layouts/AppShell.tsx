import type { ReactNode } from "react";
import { NavLink } from "react-router";

import { cn } from "@/lib/utils";

type ShellArea = "applicant" | "examiner" | "public";

interface AppShellProps {
  children: ReactNode;
  wide?: boolean;
  area?: ShellArea;
}

interface NavItem {
  to: string;
  label: string;
  end?: boolean;
}

const navigation: Record<ShellArea, NavItem[]> = {
  applicant: [
    { to: "/application", label: "Application", end: true },
    { to: "/", label: "Documents", end: true },
  ],
  examiner: [
    { to: "/admin", label: "Overview", end: true },
    { to: "/admin/applications", label: "Applications" },
  ],
  public: [],
};

function signOut(area: ShellArea) {
  if (area === "examiner") {
    localStorage.removeItem("adminToken");
    localStorage.removeItem("adminName");
    window.location.assign("/admin/login");
    return;
  }
  localStorage.removeItem("applicantToken");
  localStorage.removeItem("applicantName");
  window.location.assign("/login");
}

export function AppShell({ children, wide = false, area = "public" }: AppShellProps) {
  const links = navigation[area];
  const accountLabel = area === "examiner" ? localStorage.getItem("adminName") || "Examiner" : localStorage.getItem("applicantName") || "Account";

  return (
    <div className="min-h-svh bg-paper text-ink">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-3.5 sm:px-8">
          <NavLink to={area === "examiner" ? "/admin" : "/"} className="flex items-center gap-2.5">
            <span className="grid h-8 w-8 place-items-center rounded-md bg-accent text-xs font-semibold text-white">DV</span>
            <span className="text-sm font-semibold tracking-tight">Document verification</span>
          </NavLink>
          <div className="flex flex-wrap items-center gap-5">
            <nav className="flex gap-4 text-sm">
              {links.map((link) => (
                <NavLink
                  key={link.to}
                  to={link.to}
                  end={link.end}
                  className={({ isActive }) => cn("text-muted", isActive && "font-semibold text-ink")}
                >
                  {link.label}
                </NavLink>
              ))}
            </nav>
            {area === "public" ? (
              <NavLink to="/login" className="text-sm font-medium text-accent">
                Sign in
              </NavLink>
            ) : (
              <div className="flex items-center gap-3 text-sm">
                <span className="hidden text-muted sm:inline">{accountLabel}</span>
                <button type="button" className="font-medium text-accent" onClick={() => signOut(area)}>
                  Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>
      <main className={cn("mx-auto px-5 py-8 sm:px-8 sm:py-10", wide ? "max-w-6xl" : "max-w-3xl")}>{children}</main>
    </div>
  );
}
