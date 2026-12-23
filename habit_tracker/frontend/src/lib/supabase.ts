import {
  createClient,
  type AuthChangeEvent,
  type AuthError,
  type Session,
  type SupabaseClient,
} from "@supabase/supabase-js";

export interface SupabaseAuthSubscription {
  unsubscribe: () => void;
}

export interface SupabaseAuthAdapter {
  getSession: () => Promise<{
    data: { session: Session | null };
    error: AuthError | null;
  }>;
  refreshSession?: () => Promise<{
    data: { session: Session | null };
    error: AuthError | null;
  }>;
  onAuthStateChange: (
    callback: (event: AuthChangeEvent, session: Session | null) => void
  ) => {
    data: { subscription: SupabaseAuthSubscription };
  };
  signInWithPassword: (credentials: { email: string; password: string }) => Promise<{
    data: { session: Session | null };
    error: AuthError | null;
  }>;
  signUp: (credentials: { email: string; password: string }) => Promise<{
    data: { session: Session | null };
    error: AuthError | null;
  }>;
  signInWithOAuth: (options: {
    provider: "google";
    options?: { redirectTo?: string };
  }) => Promise<{
    data: { provider: string; url: string | null };
    error: AuthError | null;
  }>;
  signOut: () => Promise<{ error: AuthError | null }>;
}

let cachedClient: SupabaseClient | null = null;

function createSupabaseClient(): SupabaseClient {
  const url = import.meta.env.VITE_SUPABASE_URL?.trim();
  const publishableKey = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY?.trim();

  if (!url || !publishableKey) {
    throw new Error(
      "Supabase auth is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY."
    );
  }

  return createClient(url, publishableKey, {
    auth: {
      persistSession: true,
      autoRefreshToken: true,
      detectSessionInUrl: true,
    },
  });
}

export function getSupabaseClient(): SupabaseClient {
  if (!cachedClient) {
    cachedClient = createSupabaseClient();
  }
  return cachedClient;
}
