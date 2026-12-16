"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, CardBody, CardHeader, Chip, Divider, Input } from "@heroui/react";
import { Eye, EyeOff, Lock, Mail, ShieldCheck } from "lucide-react";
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
        setError("Unable to reach OrderDesk API. Check that the backend server is running.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-background via-background to-primary-50/40 px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="space-y-2 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-primary text-lg font-bold text-primary-foreground shadow-md">
            OD
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            OrderDesk
          </h1>
          <p className="text-sm text-default-500">
            Asisten order WhatsApp untuk toko &amp; distributor — dari chat langsung jadi pesanan rapi.
          </p>
        </div>

        <Card shadow="md" className="border border-divider bg-content1">
          <CardHeader className="flex items-center justify-between px-6 pt-6 pb-2">
            <div>
              <h2 className="text-base font-semibold text-foreground">Masuk ke Dashboard</h2>
              <p className="text-xs text-default-500">Gunakan akun pengelola toko Anda</p>
            </div>
            <Chip size="sm" variant="flat" color="primary" startContent={<ShieldCheck className="h-3.5 w-3.5" />}>
              Aman
            </Chip>
          </CardHeader>
          <Divider />
          <CardBody className="p-6">
            <form onSubmit={handleSubmit} className="space-y-4">
              <Input
                type="email"
                label="Email Address"
                labelPlacement="outside"
                placeholder="operator@company.com"
                value={email}
                onValueChange={setEmail}
                isRequired
                variant="bordered"
                radius="lg"
                startContent={<Mail className="h-4 w-4 text-default-400" />}
              />
              <Input
                type={showPassword ? "text" : "password"}
                label="Password"
                labelPlacement="outside"
                placeholder="Enter your password"
                value={password}
                onValueChange={setPassword}
                isRequired
                variant="bordered"
                radius="lg"
                startContent={<Lock className="h-4 w-4 text-default-400" />}
                endContent={
                  <button
                    type="button"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="text-default-400 hover:text-default-600 focus:outline-none"
                    onClick={() => setShowPassword((prev) => !prev)}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                }
              />

              {error && (
                <div className="rounded-xl border border-danger-200 bg-danger-50 px-3.5 py-2.5 text-xs font-medium text-danger-700">
                  {error}
                </div>
              )}

              <Button
                type="submit"
                color="primary"
                radius="lg"
                size="md"
                className="w-full font-semibold shadow-sm"
                isLoading={submitting}
              >
                Masuk
              </Button>
            </form>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
