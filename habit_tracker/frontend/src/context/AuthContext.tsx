import { useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { fetchCurrentUser, loginUser, registerUser } from "../api/auth";
import { ApiError, configureApiAuth, resetApiAuth } from "../api/client";
import type { UserResponse } from "../api/types";

export const AUTH_TOKEN_STORAGE_KEY = "habit_tracker_access_token";
export const SESSION_EXPIRED_MESSAGE = "Session expired — please sign in again.";

interface AuthContextValue {
  user: UserResponse | null;
  token: string | null;
  isBootstrapping: boolean;
  sessionNotice: string | null;
  login: (username: string, password: string) => Promise<UserResponse>;
  register: (username: string, password: string) => Promise<UserResponse>;
  logout: () => void;
  clearSessionNotice: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function readStoredToken(): string | null {
  if (typeof window === "undefined") {
    return null;
  }
  const value = window.localStorage.getItem(AUTH_TOKEN_STORAGE_KEY);
  return value && value.trim().length > 0 ? value : null;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [token, setToken] = useState<string | null>(readStoredToken);
  const [user, setUser] = useState<UserResponse | null>(null);
  const [isBootstrapping, setIsBootstrapping] = useState<boolean>(() => readStoredToken() !== null);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);

  const tokenRef = useRef<string | null>(token);
  tokenRef.current = token;

  const clearAuthState = useCallback(
    (notice: string | null) => {
      window.localStorage.removeItem(AUTH_TOKEN_STORAGE_KEY);
      tokenRef.current = null;
      setToken(null);
      setUser(null);
      setSessionNotice(notice);
      queryClient.clear();
    },
    [queryClient]
  );

  const handleUnauthorized = useCallback(
    (error: ApiError) => {
      if (error.code === "TOKEN_EXPIRED" || error.code === "INVALID_TOKEN") {
        clearAuthState(SESSION_EXPIRED_MESSAGE);
      }
    },
    [clearAuthState]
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
    const initialToken = readStoredToken();
    if (!initialToken) {
      setIsBootstrapping(false);
      return;
    }

    let cancelled = false;
    setIsBootstrapping(true);

    fetchCurrentUser(initialToken)
      .then((me) => {
        if (!cancelled) {
          setUser(me);
          setToken(initialToken);
          tokenRef.current = initialToken;
        }
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return;
        }
        // 401 TOKEN_EXPIRED / INVALID_TOKEN is already cleared by handleUnauthorized;
        // preserve the stored token on transient network or 5xx boot errors.
        if (err instanceof ApiError && err.status === 401) {
          clearAuthState(SESSION_EXPIRED_MESSAGE);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsBootstrapping(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [clearAuthState]);

  const login = useCallback(async (username: string, password: string): Promise<UserResponse> => {
    const tokenResp = await loginUser(username, password);
    const accessToken = tokenResp.access_token;
    const me = await fetchCurrentUser(accessToken);

    window.localStorage.setItem(AUTH_TOKEN_STORAGE_KEY, accessToken);
    tokenRef.current = accessToken;
    setToken(accessToken);
    setUser(me);
    setSessionNotice(null);
    return me;
  }, []);

  const register = useCallback(
    async (username: string, password: string): Promise<UserResponse> => {
      await registerUser({ username, password });
      return login(username, password);
    },
    [login]
  );

  const logout = useCallback(() => {
    clearAuthState(null);
  }, [clearAuthState]);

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
        login,
        register,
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
