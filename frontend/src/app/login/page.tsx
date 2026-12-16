"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, CardBody, CardHeader, Input } from "@heroui/react";
import { Lock, Mail } from "lucide-react";
import { ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const { user, token, isLoading, login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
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
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center space-y-2">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-[#0F4C81] text-lg font-bold text-white shadow-sm">
            OD
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            OrderDesk Operations
          </h1>
          <p className="text-sm text-slate-500">
            Sign in to monitor WhatsApp orders, approvals, and exceptions.
          </p>
        </div>

        <Card className="border border-slate-200 shadow-sm">
          <CardHeader className="px-6 pt-6 pb-0">
            <h2 className="text-base font-semibold text-slate-900">Staff &amp; Manager Login</h2>
          </CardHeader>
          <CardBody className="p-6">
            <form onSubmit={handleSubmit} className="space-y-4">
              <Input
                type="email"
                label="Email"
                placeholder="operator@company.com"
                value={email}
                onValueChange={setEmail}
                isRequired
                variant="bordered"
                startContent={<Mail className="h-4 w-4 text-slate-400" />}
              />
              <Input
                type="password"
                label="Password"
                placeholder="Enter your password"
                value={password}
                onValueChange={setPassword}
                isRequired
                variant="bordered"
                startContent={<Lock className="h-4 w-4 text-slate-400" />}
              />

              {error && (
                <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {error}
                </div>
              )}

              <Button
                type="submit"
                color="primary"
                className="w-full font-medium"
                isLoading={submitting}
              >
                Sign in
              </Button>
            </form>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
