import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { LogOut } from "lucide-react";
import { useState } from "react";
import { BrowserRouter, Navigate, Outlet, Route, Routes, useNavigate } from "react-router-dom";
import { ApiError } from "./api/client";
import { Layout } from "./components/Layout";
import {
  ONBOARDING_SEEN_STORAGE_KEY,
  OnboardingModal,
} from "./components/onboarding/OnboardingModal";
import { Button } from "./components/ui";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { AuthPage } from "./pages/AuthPage";
import { DomainDetailPage } from "./pages/DomainDetailPage";
import { DomainsPage } from "./pages/DomainsPage";
import { HistoryPage } from "./pages/HistoryPage";
import { TodayPage } from "./pages/TodayPage";

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        refetchOnWindowFocus: false,
      },
    },
  });
}

function BootstrappingScreen() {
  return (
    <div
      role="status"
      className="flex min-h-screen items-center justify-center bg-slate-50 text-sm text-slate-500 dark:bg-slate-950 dark:text-slate-400"
    >
      Verifying session...
    </div>
  );
}

function ProtectedRoute() {
  const { user, isBootstrapping } = useAuth();
  if (isBootstrapping) {
    return <BootstrappingScreen />;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <Outlet />;
}

function PublicOnlyRoute() {
  const { user, isBootstrapping } = useAuth();
  if (isBootstrapping) {
    return <BootstrappingScreen />;
  }
  if (user) {
    return <Navigate to="/" replace />;
  }
  return <Outlet />;
}

function AuthenticatedLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [isGuideOpen, setIsGuideOpen] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem(ONBOARDING_SEEN_STORAGE_KEY) !== "true";
    } catch {
      return false;
    }
  });

  const handleCloseGuide = () => {
    setIsGuideOpen(false);
    try {
      window.localStorage.setItem(ONBOARDING_SEEN_STORAGE_KEY, "true");
    } catch {
      // Ignore storage failures
    }
  };

  const handleSignOut = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const userIdentityLabel = user?.display_name?.trim() || user?.email || "User";

  return (
    <>
      <Layout
        onOpenGuide={() => setIsGuideOpen(true)}
        headerRight={
          user ? (
            <div className="flex items-center gap-2">
              <span className="max-w-[96px] truncate text-xs font-medium text-slate-600 sm:max-w-none dark:text-slate-300">
                {userIdentityLabel}
              </span>
              <Button
                variant="secondary"
                size="sm"
                onClick={handleSignOut}
                aria-label="Sign out"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                <span className="hidden sm:inline">Sign Out</span>
              </Button>
            </div>
          ) : null
        }
      />
      <OnboardingModal open={isGuideOpen} onClose={handleCloseGuide} />
    </>
  );
}

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<AuthPage />} />
      </Route>
      <Route element={<ProtectedRoute />}>
        <Route element={<AuthenticatedLayout />}>
          <Route path="/" element={<TodayPage />} />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/history/:date" element={<HistoryPage />} />
          <Route path="/domains" element={<DomainsPage />} />
          <Route path="/domains/:id" element={<DomainDetailPage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

const defaultQueryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (failureCount, error) => {
        if (failureCount >= 2) {
          return false;
        }
        // Automatically retry transient Render cold-start 502/503/504 or network errors.
        if (error instanceof ApiError) {
          return error.status === 502 || error.status === 503 || error.status === 504;
        }
        return error instanceof TypeError;
      },
      retryDelay: (attemptIndex) => Math.min(2500 * (attemptIndex + 1), 6000),
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={defaultQueryClient}>
      <ThemeProvider>
        <AuthProvider>
          <BrowserRouter>
            <AppRoutes />
          </BrowserRouter>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
