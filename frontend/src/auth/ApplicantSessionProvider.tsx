import { useCallback, useMemo, useState, type ReactNode } from "react";
import { Navigate } from "react-router";

import {
  ApplicantSessionContext,
  applicantNameKey,
  applicantTokenKey,
} from "@/auth/applicantSession";
import { useApplicantSession } from "@/hooks/useApplicantSession";

interface ApplicantSessionProviderProps {
  children: ReactNode;
}

export function ApplicantSessionProvider({ children }: ApplicantSessionProviderProps) {
  const [token, setToken] = useState(() => localStorage.getItem(applicantTokenKey));
  const [name, setName] = useState(() => localStorage.getItem(applicantNameKey) ?? "");

  const signIn = useCallback((nextToken: string, nextName: string) => {
    localStorage.setItem(applicantTokenKey, nextToken);
    localStorage.setItem(applicantNameKey, nextName);
    setToken(nextToken);
    setName(nextName);
  }, []);

  const signOut = useCallback(() => {
    localStorage.removeItem(applicantTokenKey);
    localStorage.removeItem(applicantNameKey);
    setToken(null);
    setName("");
  }, []);

  const value = useMemo(
    () => ({ signedIn: Boolean(token), name, signIn, signOut }),
    [name, signIn, signOut, token],
  );

  return <ApplicantSessionContext.Provider value={value}>{children}</ApplicantSessionContext.Provider>;
}

interface SessionGateProps {
  children: ReactNode;
}

export function RequireApplicant({ children }: SessionGateProps) {
  const { signedIn } = useApplicantSession();
  if (!signedIn) {
    return <Navigate to="/login" replace />;
  }
  return children;
}

export function RedirectSignedIn({ children }: SessionGateProps) {
  const { signedIn } = useApplicantSession();
  if (signedIn) {
    return <Navigate to="/" replace />;
  }
  return children;
}
