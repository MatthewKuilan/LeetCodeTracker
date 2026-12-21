import { createContext, useCallback, useContext, useEffect, useRef, useState, type PropsWithChildren } from "react";
import { ApiError, apiRequest } from "../api";

export interface AuthUser {
  id: number;
  email: string;
  created_at: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  error: string;
  refreshUser: () => Promise<AuthUser | null>;
  clearSession: () => void;
  logout: () => Promise<void>;
  request: <T>(path: string, options?: RequestInit) => Promise<T>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: PropsWithChildren) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const requestVersion = useRef(0);

  const clearSession = useCallback(() => {
    // Ignore any session check that was started before the session ended.
    requestVersion.current += 1;
    setUser(null);
    setError("");
    setLoading(false);
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiRequest("/api/logout", { method: "POST" });
    } catch (cause) {
      if (!(cause instanceof ApiError && cause.status === 401)) throw cause;
    }
    clearSession();
  }, [clearSession]);

  const request = useCallback(
    <T,>(path: string, options?: RequestInit) => apiRequest<T>(path, options, clearSession),
    [clearSession],
  );

  // Ask the backend to validate its HttpOnly cookie and return the current user.
  const refreshUser = useCallback(async (): Promise<AuthUser | null> => {
    const requestId = ++requestVersion.current;

    try {
      const currentUser = await apiRequest<AuthUser>("/api/me");
      if (requestId !== requestVersion.current) return null;
      setUser(currentUser);
      setError("");
      return currentUser;
    } catch (cause) {
      if (requestId === requestVersion.current) {
        setUser(null);
        setError(cause instanceof ApiError && cause.status === 401
          ? "" : cause instanceof Error ? cause.message : "Could not verify your session.");
      }
      return null;
    } finally {
      if (requestId === requestVersion.current) setLoading(false);
    }
  }, []);

  // Restore the session when the app starts, including after a browser refresh.
  useEffect(() => {
    // The callback only starts a network request; state changes happen on its response.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refreshUser();
  }, [refreshUser]);

  return (
    <AuthContext.Provider value={{ user, loading, error, refreshUser, clearSession, logout, request }}>
      {children}
    </AuthContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider.");
  return context;
}
