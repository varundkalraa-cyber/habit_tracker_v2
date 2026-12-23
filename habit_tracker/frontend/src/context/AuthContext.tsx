import type { Session } from "@supabase/supabase-js";
import { useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { fetchCurrentUser } from "../api/auth";
import { ApiError, configureApiAuth, resetApiAuth } from "../api/client";
import type { UserResponse } from "../api/types";
import { getSupabaseClient, type SupabaseAuthAdapter } from "../lib/supabase";

export const SESSION_EXPIRED_MESSAGE = "Session expired — please sign in again.";

export interface SignUpResult {
  user: UserResponse | null;
  requiresEmailConfirmation: boolean;
}

interface AuthContextValue {
  user: UserResponse | null;
  token: string | null;
  isBootstrapping: boolean;
  sessionNotice: string | null;
  signInWithEmail: (email: string, password: string) => Promise<UserResponse>;
  signUpWithEmail: (email: string, password: string) => Promise<SignUpResult>;
  signInWithGoogle: () => Promise<void>;
  logout: () => Promise<void>;
  clearSessionNotice: () => void;
}

function buildProvisionalUserFromSession(session: Session): UserResponse {
  const email = session.user?.email ?? "";
  const metadata = session.user?.user_metadata as
    | { full_name?: unknown; name?: unknown }
    | undefined;
  const rawName =
    typeof metadata?.full_name === "string" && metadata.full_name.trim().length > 0
      ? metadata.full_name.trim()
      : typeof metadata?.name === "string" && metadata.name.trim().length > 0
        ? metadata.name.trim()
        : null;
  return {
    user_id: 0,
    email,
    display_name: rawName,
  };
}

const AuthContext = createContext<AuthContextValue | null>(null);

export interface AuthProviderProps {
  children: ReactNode;
  authClient?: SupabaseAuthAdapter;
}

export function AuthProvider({ children, authClient }: AuthProviderProps) {
  const queryClient = useQueryClient();
  const supabaseAuth = useMemo<SupabaseAuthAdapter>(
    () => authClient ?? getSupabaseClient().auth,
    [authClient]
  );

  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<UserResponse | null>(null);
  const [isBootstrapping, setIsBootstrapping] = useState<boolean>(true);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);

  const tokenRef = useRef<string | null>(null);
  const userRef = useRef<UserResponse | null>(null);
  const resolvedTokenRef = useRef<string | null>(null);
  const inFlightMeRef = useRef<{ token: string; promise: Promise<UserResponse> } | null>(null);
  const handlingUnauthorizedRef = useRef<boolean>(false);

  tokenRef.current = token;
  userRef.current = user;

  const clearLocalAuthState = useCallback(
    (notice?: string | null) => {
      tokenRef.current = null;
      userRef.current = null;
      resolvedTokenRef.current = null;
      inFlightMeRef.current = null;
      setToken(null);
      setUser(null);
      if (notice !== undefined) {
        setSessionNotice(notice);
      }
      queryClient.clear();
    },
    [queryClient]
  );

  const syncUserForToken = useCallback(async (accessToken: string): Promise<UserResponse> => {
    tokenRef.current = accessToken;
    setToken(accessToken);

    if (resolvedTokenRef.current === accessToken && userRef.current) {
      return userRef.current;
    }

    if (inFlightMeRef.current && inFlightMeRef.current.token === accessToken) {
      return inFlightMeRef.current.promise;
    }

    const promise = fetchCurrentUser(accessToken)
      .then((me) => {
        if (tokenRef.current === accessToken) {
          resolvedTokenRef.current = accessToken;
          userRef.current = me;
          setUser(me);
          setSessionNotice(null);
        }
        return me;
      })
      .finally(() => {
        if (inFlightMeRef.current?.token === accessToken) {
          inFlightMeRef.current = null;
        }
      });

    inFlightMeRef.current = { token: accessToken, promise };
    return promise;
  }, []);

  const handleUnauthorized = useCallback(
    (_error: ApiError) => {
      if (handlingUnauthorizedRef.current) {
        return;
      }
      handlingUnauthorizedRef.current = true;
      const failedToken = tokenRef.current;

      const finishSignOut = () => {
        clearLocalAuthState(SESSION_EXPIRED_MESSAGE);
        return supabaseAuth.signOut().catch(() => undefined);
      };

      const attemptRefresh = async () => {
        if (supabaseAuth.refreshSession) {
          try {
            const { data, error } = await supabaseAuth.refreshSession();
            const freshToken = data.session?.access_token ?? null;
            if (!error && freshToken && freshToken !== failedToken) {
              tokenRef.current = freshToken;
              setToken(freshToken);
              await syncUserForToken(freshToken);
              await queryClient.invalidateQueries();
              return;
            }
          } catch {
            // Fall through to clean sign-out when refresh fails
          }
        }
        await finishSignOut();
      };

      void attemptRefresh().finally(() => {
        handlingUnauthorizedRef.current = false;
      });
    },
    [clearLocalAuthState, queryClient, supabaseAuth, syncUserForToken]
  );

  useEffect(() => {
    configureApiAuth({
      getToken: () => tokenRef.current,
      onUnauthorized: handleUnauthorized,
    });
    return () => {
      resetApiAuth();
    };
  }, [handleUnauthorized]);

  useEffect(() => {
    let cancelled = false;
    setIsBootstrapping(true);

    const {
      data: { subscription },
    } = supabaseAuth.onAuthStateChange((event, session) => {
      if (cancelled) {
        return;
      }

      if (event === "SIGNED_OUT" || !session?.access_token) {
        clearLocalAuthState();
        return;
      }

      const nextToken = session.access_token;
      tokenRef.current = nextToken;
      setToken(nextToken);

      if (event === "TOKEN_REFRESHED") {
        if (userRef.current && userRef.current.user_id !== 0) {
          resolvedTokenRef.current = nextToken;
        } else {
          void syncUserForToken(nextToken).catch(() => undefined);
        }
        return;
      }

      if (event === "SIGNED_IN") {
        void syncUserForToken(nextToken).catch(() => undefined);
      }
    });

    supabaseAuth
      .getSession()
      .then(async ({ data, error }) => {
        if (cancelled) {
          return;
        }
        if (error) {
          setSessionNotice(error.message || "Authentication failed. Please sign in again.");
          return;
        }
        const initialSession = data.session;
        const initialToken = initialSession?.access_token ?? null;
        if (!initialSession || !initialToken) {
          return;
        }

        // Hydrate immediately from Supabase's cached session so cold-start
        // wakeups on Render never trap the user on a blank boot screen or
        // falsely bounce them to /login on transient 5xx/network errors.
        tokenRef.current = initialToken;
        setToken(initialToken);
        if (!userRef.current) {
          const provisionalUser = buildProvisionalUserFromSession(initialSession);
          userRef.current = provisionalUser;
          setUser(provisionalUser);
        }
        setIsBootstrapping(false);

        try {
          await syncUserForToken(initialToken);
        } catch (err: unknown) {
          if (cancelled) {
            return;
          }
          // 401 is handled by apiRequest's onUnauthorized callback (which tries
          // refreshSession() first before signing out). Transient 5xx/network
          // errors preserve the cached Supabase session.
          if (err instanceof ApiError && err.status === 401 && tokenRef.current !== null) {
            handleUnauthorized(err);
          }
        }
      })
      .catch(() => undefined)
      .finally(() => {
        if (!cancelled) {
          setIsBootstrapping(false);
        }
      });

    return () => {
      cancelled = true;
      subscription.unsubscribe();
    };
  }, [clearLocalAuthState, handleUnauthorized, supabaseAuth, syncUserForToken]);

  const signInWithEmail = useCallback(
    async (email: string, password: string): Promise<UserResponse> => {
      const { data, error } = await supabaseAuth.signInWithPassword({ email, password });
      if (error) {
        throw error;
      }
      const accessToken = data.session?.access_token;
      if (!accessToken) {
        throw new Error("No active session returned. Please try again.");
      }
      return syncUserForToken(accessToken);
    },
    [supabaseAuth, syncUserForToken]
  );

  const signUpWithEmail = useCallback(
    async (email: string, password: string): Promise<SignUpResult> => {
      const { data, error } = await supabaseAuth.signUp({ email, password });
      if (error) {
        throw error;
      }
      const accessToken = data.session?.access_token;
      if (!accessToken) {
        return { user: null, requiresEmailConfirmation: true };
      }
      const me = await syncUserForToken(accessToken);
      return { user: me, requiresEmailConfirmation: false };
    },
    [supabaseAuth, syncUserForToken]
  );

  const signInWithGoogle = useCallback(async (): Promise<void> => {
    const { error } = await supabaseAuth.signInWithOAuth({
      provider: "google",
      options: {
        redirectTo: window.location.origin,
      },
    });
    if (error) {
      throw error;
    }
  }, [supabaseAuth]);

  const logout = useCallback(async (): Promise<void> => {
    clearLocalAuthState(null);
    await supabaseAuth.signOut();
  }, [clearLocalAuthState, supabaseAuth]);

  const clearSessionNotice = useCallback(() => {
    setSessionNotice(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isBootstrapping,
        sessionNotice,
        signInWithEmail,
        signUpWithEmail,
        signInWithGoogle,
        logout,
        clearSessionNotice,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}
