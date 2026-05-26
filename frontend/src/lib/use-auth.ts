"use client";

import { useCallback, useEffect, useState } from "react";
import { auth, tokenStore, type AuthUser } from "@/lib/api";

interface AuthState {
  user: AuthUser | null;
  loading: boolean;
}

export function useAuth() {
  const [state, setState] = useState<AuthState>({ user: null, loading: true });

  const refresh = useCallback(async () => {
    if (!tokenStore.get()) {
      setState({ user: null, loading: false });
      return;
    }
    try {
      const u = await auth.me();
      setState({ user: u, loading: false });
    } catch {
      tokenStore.clear();
      setState({ user: null, loading: false });
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const login = useCallback(async (email: string, password: string) => {
    const r = await auth.login(email, password);
    tokenStore.set(r.access_token);
    setState({ user: r.user, loading: false });
    return r.user;
  }, []);

  const logout = useCallback(() => {
    tokenStore.clear();
    setState({ user: null, loading: false });
  }, []);

  return { ...state, login, logout, refresh };
}
