import { useContext } from "react";

import { ApplicantSessionContext, type ApplicantSessionValue } from "@/auth/applicantSession";

export function useApplicantSession(): ApplicantSessionValue {
  const value = useContext(ApplicantSessionContext);
  if (!value) {
    throw new Error("useApplicantSession must be used inside ApplicantSessionProvider");
  }
  return value;
}
