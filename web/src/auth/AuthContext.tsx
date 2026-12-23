import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { setSessionExpiredHandler, tokens } from "../api/client";
import { authApi } from "../api/endpoints";
import type { AuthResponse, User, UserRole } from "../api/types";

interface AuthState {
  user: User | null;
  ready: boolean; // the saved session has been checked
  signIn: (res: AuthResponse) => void;
  signOut: () => Promise<void>;
  setUser: (u: User) => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    setSessionExpiredHandler(() => setUser(null));
    if (!tokens.access) {
      setReady(true);
      return;
    }
    authApi
      .me()
      .then(setUser)
      .catch(() => tokens.clear())
      .finally(() => setReady(true));
  }, []);

  const signIn = useCallback((res: AuthResponse) => {
    tokens.save(res);
    setUser(res.user);
  }, []);

  const signOut = useCallback(async () => {
    try {
      await authApi.logout();
    } catch {
      /* already logged out on the server */
    }
    tokens.clear();
    setUser(null);
  }, []);

  const value = useMemo(() => ({ user, ready, signIn, signOut, setUser }), [user, ready, signIn, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

export function homePath(role: UserRole | undefined): string {
  if (role === "ADMIN") return "/admin";
  if (role === "RESCUER") return "/rescuer";
  return "/home";
}
