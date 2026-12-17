"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Eye, EyeOff, Lock, Mail } from "lucide-react";
import { ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const { user, token, isLoading, login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!isLoading && user && token) {
      router.replace("/");
    }
  }, [isLoading, user, token, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      router.replace("/");
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError(err.message);
      } else {
        setError("Tidak dapat menghubungi server OrderDesk. Periksa kembali koneksi Anda.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-background px-4 py-12">
      <a href="#login-form" className="skip-link">
        Lompat ke formulir masuk
      </a>
      <div className="w-full max-w-md space-y-6">
        <div className="space-y-2 text-center">
          <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-md bg-default-100 text-lg font-semibold text-default-900">
            OD
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            OrderDesk
          </h1>
          <p className="text-sm text-default-500">
            Asisten order WhatsApp untuk toko & distributor — dari chat langsung jadi pesanan rapi.
          </p>
        </div>

        <form
          id="login-form"
          onSubmit={handleSubmit}
          className="space-y-6 rounded-md border border-divider bg-content1 p-6"
        >
          <div>
            <h2 className="text-base font-semibold text-foreground">Masuk ke Dashboard</h2>
            <p className="text-xs text-default-500">
              Gunakan akun pengelola toko Anda
            </p>
          </div>

          <div className="space-y-2">
            <label htmlFor="login-email" className="field-label">
              Email
            </label>
            <div className="relative">
              <Mail className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-default-400" />
              <input
                id="login-email"
                type="email"
                placeholder="operator@orderdesk.demo"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="focus-ring w-full rounded-md border border-divider bg-content1 pl-10 pr-3 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                aria-required="true"
                autoComplete="email"
              />
            </div>
          </div>

          <div className="relative space-y-2">
            <label htmlFor="login-password" className="field-label">
              Kata Sandi
            </label>
            <div className="relative">
              <Lock className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-default-400" />
              <input
                id="login-password"
                type={showPassword ? "text" : "password"}
                placeholder="Masukkan kata sandi"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                className="focus-ring w-full rounded-md border border-divider bg-content1 pl-10 pr-10 py-2 text-sm text-foreground placeholder-default-400 focus:border-primary transition-colors"
                aria-required="true"
                autoComplete="current-password"
              />
              <button
                type="button"
                aria-label={showPassword ? "Sandi disembunyikan" : "Sandi ditampilkan"}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-default-400 hover:text-default-600 focus:outline-none transition-colors"
                onClick={() => setShowPassword((prev) => !prev)}
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          {error && (
            <div className="rounded-md border border-danger bg-danger-50 px-3 py-2 text-xs text-danger-700" role="alert">
              {error}
            </div>
          )}

          <button
            type="submit"
            className="focus-ring w-full rounded-md border border-primary bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground hover:bg-primary-800 transition-colors disabled:opacity-50 disabled:pointer-events-none"
            disabled={submitting}
          >
            {submitting ? "Memproses…" : "Masuk"}
          </button>

          <p className="text-xs text-default-500 text-center">
            Belum punya akun?{" "}
            <a href="/register" className="font-medium text-primary hover:underline">
              Daftar sebagai pemilik bisnis
            </a>
          </p>
        </form>
      </div>
    </div>
  );
}
