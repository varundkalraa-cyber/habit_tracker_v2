import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { LogOut } from "lucide-react";
import { BrowserRouter, Navigate, Outlet, Route, Routes, useNavigate } from "react-router-dom";
import { Layout } from "./components/Layout";
import { Button } from "./components/ui";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { AuthPage } from "./pages/AuthPage";
import { PlaceholderPage } from "./pages/PlaceholderPage";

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

  const handleSignOut = () => {
    logout();
    navigate("/login", { replace: true });
  };

  return (
    <Layout
      headerRight={
        user ? (
          <div className="flex items-center gap-2">
            <span className="max-w-[96px] truncate text-xs font-medium text-slate-600 sm:max-w-none dark:text-slate-300">
              {user.username}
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
          <Route
            path="/"
            element={
              <PlaceholderPage
                title="Today"
                description="Unified Today + Dashboard check-in view will be wired in Ticket 03."
              />
            }
          />
          <Route
            path="/history"
            element={
              <PlaceholderPage
                title="History"
                description="Historical day inspection and backfilling will be wired in Ticket 04."
              />
            }
          />
          <Route
            path="/history/:date"
            element={
              <PlaceholderPage
                title="History"
                description="Historical day inspection and backfilling will be wired in Ticket 04."
              />
            }
          />
          <Route
            path="/domains"
            element={
              <PlaceholderPage
                title="Manage Domains"
                description="Domain and Task CRUD management will be wired in Ticket 02."
              />
            }
          />
          <Route
            path="/domains/:id"
            element={
              <PlaceholderPage
                title="Domain Analytics"
                description="Per-domain analytics and result history will be wired in Ticket 04."
              />
            }
          />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

const defaultQueryClient = createQueryClient();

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
