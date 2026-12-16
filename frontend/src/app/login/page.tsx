"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, CardBody, CardHeader, Input } from "@heroui/react";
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
      <div className="w-full max-w-md space-y-6">
        <div className="space-y-2 text-center">
          <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-xl bg-default-100 text-lg font-semibold text-default-900">
            OD
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            OrderDesk
          </h1>
          <p className="text-sm text-default-500">
            Asisten order WhatsApp untuk toko & distributor — dari chat langsung jadi pesanan rapi.
          </p>
        </div>

        <Card className="border border-divider bg-content1 rounded-xl">
          <CardHeader className="px-6 pt-6 pb-2">
            <div>
              <h2 className="text-base font-semibold text-foreground">Masuk ke Dashboard</h2>
              <p className="text-xs text-default-500">
                Gunakan akun pengelola toko Anda
              </p>
            </div>
          </CardHeader>
          <CardBody className="p-6">
            <form onSubmit={handleSubmit} className="space-y-6">
              <Input
                type="email"
                label="Email"
                labelPlacement="outside"
                placeholder="operator@orderdesk.demo"
                value={email}
                onValueChange={setEmail}
                isRequired
                variant="bordered"
                radius="lg"
                startContent={<Mail className="h-4 w-4 text-default-400" />}
              />
              <Input
                type={showPassword ? "text" : "password"}
                label="Kata Sandi"
                labelPlacement="outside"
                placeholder="Masukkan kata sandi"
                value={password}
                onValueChange={setPassword}
                isRequired
                variant="bordered"
                radius="lg"
                startContent={<Lock className="h-4 w-4 text-default-400" />}
                endContent={
                  <button
                    type="button"
                    aria-label={showPassword ? "Sandi disembunyikan" : "Sandi ditampilkan"}
                    className="text-default-400 hover:text-default-600 focus:outline-none"
                    onClick={() => setShowPassword((prev) => !prev)}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                }
              />

              {error && (
                <div className="rounded-lg border border-divider bg-content1 px-3 py-2 text-xs text-default-500">
                  {error}
                </div>
              )}

              <Button
                type="submit"
                color="primary"
                radius="lg"
                size="md"
                className="w-full font-semibold"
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
