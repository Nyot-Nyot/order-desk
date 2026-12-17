"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  ACCESS_TOKEN_KEY,
  REFRESH_TOKEN_KEY,
  TOKEN_REFRESHED_EVENT,
  api,
} from "@/lib/api";
import type { UserProfile } from "@/types/api";

interface AuthContextValue {
  token: string | null;
  user: UserProfile | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string, tenantName?: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const loadSession = useCallback(async (storedToken: string | null) => {
    if (!storedToken) {
      setToken(null);
      setUser(null);
      setIsLoading(false);
      return;
    }
    try {
      const profile = await api.me(storedToken);
      setToken(storedToken);
      setUser(profile);
    } catch {
      window.localStorage.removeItem(ACCESS_TOKEN_KEY);
      window.localStorage.removeItem(REFRESH_TOKEN_KEY);
      setToken(null);
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    const stored = window.localStorage.getItem(ACCESS_TOKEN_KEY);
    void loadSession(stored);
  }, [loadSession]);

  // Keep the in-memory token aligned with silent refresh-token rotations.
  useEffect(() => {
    const onRefreshed = (event: Event) => {
      const detail = (event as CustomEvent<string>).detail;
      if (detail) {
        setToken(detail);
      }
    };
    window.addEventListener(TOKEN_REFRESHED_EVENT, onRefreshed);
    return () => window.removeEventListener(TOKEN_REFRESHED_EVENT, onRefreshed);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const session = await api.login(email, password);
    window.localStorage.setItem(ACCESS_TOKEN_KEY, session.access_token);
    window.localStorage.setItem(REFRESH_TOKEN_KEY, session.refresh_token);
    setToken(session.access_token);
    setUser(session.user);
  }, []);

  const register = useCallback(async (email: string, password: string, fullName: string, tenantName?: string) => {
    const session = await api.register({
      email,
      password,
      full_name: fullName,
      tenant_name: tenantName?.trim() ? tenantName.trim() : null,
    });
    window.localStorage.setItem(ACCESS_TOKEN_KEY, session.access_token);
    window.localStorage.setItem(REFRESH_TOKEN_KEY, session.refresh_token);
    setToken(session.access_token);
    setUser(session.user);
  }, []);

  const logout = useCallback(async () => {
    if (token) {
      try {
        await api.logout(token);
      } catch {
        // Always clear local session even if token already expired on server.
      }
    }
    window.localStorage.removeItem(ACCESS_TOKEN_KEY);
    window.localStorage.removeItem(REFRESH_TOKEN_KEY);
    setToken(null);
    setUser(null);
  }, [token]);

  const refreshProfile = useCallback(async () => {
    await loadSession(token);
  }, [loadSession, token]);

  return (
    <AuthContext.Provider value={{ token, user, isLoading, login, register, logout, refreshProfile }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
