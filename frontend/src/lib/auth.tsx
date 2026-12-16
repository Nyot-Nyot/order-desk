"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { UserProfile } from "@/types/api";

const STORAGE_KEY = "orderdesk_auth_token";

interface AuthContextValue {
  token: string | null;
  user: UserProfile | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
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
      window.localStorage.removeItem(STORAGE_KEY);
      setToken(null);
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    void loadSession(stored);
  }, [loadSession]);

  const login = useCallback(async (email: string, password: string) => {
    const session = await api.login(email, password);
    window.localStorage.setItem(STORAGE_KEY, session.access_token);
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
    window.localStorage.removeItem(STORAGE_KEY);
    setToken(null);
    setUser(null);
  }, [token]);

  const refreshProfile = useCallback(async () => {
    await loadSession(token);
  }, [loadSession, token]);

  return (
    <AuthContext.Provider value={{ token, user, isLoading, login, logout, refreshProfile }}>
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
