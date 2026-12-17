import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { ThemeProvider } from "./context/ThemeContext";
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

export function AppRoutes() {
  return (
    <Routes>
      <Route
        path="/login"
        element={
          <div className="mx-auto flex min-h-screen max-w-md items-center px-4">
            <div className="w-full">
              <PlaceholderPage
                title="Sign In"
                description="Authentication screens will be wired in Ticket 01B."
              />
            </div>
          </div>
        }
      />
      <Route element={<Layout />}>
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
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

const defaultQueryClient = createQueryClient();

export function App() {
  return (
    <QueryClientProvider client={defaultQueryClient}>
      <ThemeProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}

export default App;
