import { createContext } from "react";

export interface ApplicantSessionValue {
  signedIn: boolean;
  name: string;
  signIn: (token: string, name: string) => void;
  signOut: () => void;
}

export const ApplicantSessionContext = createContext<ApplicantSessionValue | null>(null);

export const applicantTokenKey = "applicantToken";
export const applicantNameKey = "applicantName";
