import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { request, setUnauthorizedHandler, tokenStore } from "../api/client";
import type { Role, User } from "../api/types";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  guestLogin: () => Promise<void>;
  logout: () => void;
  can: (...roles: Role[]) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(() => tokenStore.get() !== null);

  const logout = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null));
    if (!tokenStore.get()) return;
    request<User>("/api/v1/auth/me")
      .then(setUser)
      .catch(() => tokenStore.clear())
      .finally(() => setLoading(false));
  }, []);

  const signIn = useCallback(async (path: string, body: unknown) => {
    const t = await request<{ access_token: string }>(path, { method: "POST", body: JSON.stringify(body) });
    tokenStore.set(t.access_token);
    setUser(await request<User>("/api/v1/auth/me"));
  }, []);

  const login = useCallback(
    async (email: string, password: string) => signIn("/api/v1/auth/login", { email, password }),
    [signIn],
  );
  const guestLogin = useCallback(async () => signIn("/api/v1/auth/guest", {}), [signIn]);

  const value = useMemo<AuthState>(
    () => ({ user, loading, login, guestLogin, logout, can: (...roles) => !!user && roles.includes(user.role) }),
    [user, loading, login, guestLogin, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
