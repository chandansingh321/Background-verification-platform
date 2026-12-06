import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router";

import { AdminLoginPage, ApplicationDetailPage, ApplicationsPage, DashboardPage } from "@/features/admin/AdminPages";
import { ApplicationPage } from "@/features/applications/ApplicationPage";
import { ApplyPage } from "@/features/applications/ApplyPage";
import { ApplicantSessionProvider, RedirectSignedIn, RequireApplicant } from "@/auth/ApplicantSessionProvider";
import { LoginPage, RegisterPage } from "@/features/auth/AccountPages";
import { HomePage } from "@/pages/HomePage";

const queryClient = new QueryClient();

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ApplicantSessionProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<RedirectSignedIn><LoginPage /></RedirectSignedIn>} />
            <Route path="/register" element={<RedirectSignedIn><RegisterPage /></RedirectSignedIn>} />
            <Route path="/" element={<RequireApplicant><ApplyPage /></RequireApplicant>} />
            <Route path="/application" element={<RequireApplicant><ApplicationPage /></RequireApplicant>} />
            <Route path="/status" element={<Navigate to="/application" replace />} />
            <Route path="/system" element={<HomePage />} />
            <Route path="/admin/login" element={<AdminLoginPage />} />
            <Route path="/admin" element={<DashboardPage />} />
            <Route path="/admin/applications" element={<ApplicationsPage />} />
            <Route path="/admin/applications/:applicationId" element={<ApplicationDetailPage />} />
            <Route path="*" element={<Navigate to="/login" replace />} />
          </Routes>
        </BrowserRouter>
      </ApplicantSessionProvider>
    </QueryClientProvider>
  );
}
