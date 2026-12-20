import type { AuthChangeEvent, AuthError, Session } from "@supabase/supabase-js";
import { vi } from "vitest";
import type { SupabaseAuthAdapter } from "../lib/supabase";

type AuthListener = (event: AuthChangeEvent, session: Session | null) => void;

export function makeMockSession(
  accessToken: string,
  overrides: Partial<Session> = {}
): Session {
  return {
    access_token: accessToken,
    refresh_token: `refresh-${accessToken}`,
    expires_in: 3600,
    token_type: "bearer",
    user: {
      id: "00000000-0000-0000-0000-000000000001",
      aud: "authenticated",
      role: "authenticated",
      email: "varun@example.com",
      app_metadata: {},
      user_metadata: {},
      created_at: "2026-03-10T00:00:00Z",
    },
    ...overrides,
  } as Session;
}

export function makeMockAuthError(message: string, status = 400): AuthError {
  return {
    name: "AuthApiError",
    message,
    status,
  } as AuthError;
}

export interface MockSupabaseAuth extends SupabaseAuthAdapter {
  getSession: ReturnType<typeof vi.fn<SupabaseAuthAdapter["getSession"]>>;
  onAuthStateChange: ReturnType<typeof vi.fn<SupabaseAuthAdapter["onAuthStateChange"]>>;
  signInWithPassword: ReturnType<typeof vi.fn<SupabaseAuthAdapter["signInWithPassword"]>>;
  signUp: ReturnType<typeof vi.fn<SupabaseAuthAdapter["signUp"]>>;
  signInWithOAuth: ReturnType<typeof vi.fn<SupabaseAuthAdapter["signInWithOAuth"]>>;
  signOut: ReturnType<typeof vi.fn<SupabaseAuthAdapter["signOut"]>>;
  emitAuthStateChange: (event: AuthChangeEvent, session: Session | null) => void;
  setCurrentSession: (session: Session | null) => void;
}

export function createMockSupabaseAuth(initialSession: Session | null = null): MockSupabaseAuth {
  let currentSession: Session | null = initialSession;
  const listeners = new Set<AuthListener>();

  const emitAuthStateChange = (event: AuthChangeEvent, session: Session | null) => {
    currentSession = session;
    for (const listener of Array.from(listeners)) {
      listener(event, session);
    }
  };

  const getSession = vi.fn<SupabaseAuthAdapter["getSession"]>(async () => ({
    data: { session: currentSession },
    error: null,
  }));

  const onAuthStateChange = vi.fn<SupabaseAuthAdapter["onAuthStateChange"]>((callback) => {
    listeners.add(callback);
    return {
      data: {
        subscription: {
          unsubscribe: () => {
            listeners.delete(callback);
          },
        },
      },
    };
  });

  const signInWithPassword = vi.fn<SupabaseAuthAdapter["signInWithPassword"]>(
    async ({ email }) => {
      const session = makeMockSession("supabase-signin-jwt", {
        user: {
          ...makeMockSession("supabase-signin-jwt").user,
          email,
        },
      });
      emitAuthStateChange("SIGNED_IN", session);
      return { data: { session }, error: null };
    }
  );

  const signUp = vi.fn<SupabaseAuthAdapter["signUp"]>(async ({ email }) => {
    const session = makeMockSession("supabase-signup-jwt", {
      user: {
        ...makeMockSession("supabase-signup-jwt").user,
        email,
      },
    });
    emitAuthStateChange("SIGNED_IN", session);
    return { data: { session }, error: null };
  });

  const signInWithOAuth = vi.fn<SupabaseAuthAdapter["signInWithOAuth"]>(
    async ({ provider }) => ({
      data: {
        provider,
        url: "https://example.supabase.co/auth/v1/authorize?provider=google",
      },
      error: null,
    })
  );

  const signOut = vi.fn<SupabaseAuthAdapter["signOut"]>(async () => {
    emitAuthStateChange("SIGNED_OUT", null);
    return { error: null };
  });

  return {
    getSession,
    onAuthStateChange,
    signInWithPassword,
    signUp,
    signInWithOAuth,
    signOut,
    emitAuthStateChange,
    setCurrentSession: (session: Session | null) => {
      currentSession = session;
    },
  };
}
