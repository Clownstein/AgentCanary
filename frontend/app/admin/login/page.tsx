"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { login } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";

export default function AdminLoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      await login(email, password);
      router.replace("/admin/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "login failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-[70vh] max-w-md items-center px-4 py-10">
      <Card className="w-full">
        <CardTitle>Alderline administrative sign in</CardTitle>
        <CardDescription>Use a privileged research-environment account.</CardDescription>
        <form onSubmit={submit} className="mt-6 space-y-4">
          <Input type="email" required autoComplete="username" placeholder="admin@example.com" value={email} onChange={(event) => setEmail(event.target.value)} />
          <Input type="password" required autoComplete="current-password" placeholder="Password" value={password} onChange={(event) => setPassword(event.target.value)} />
          {error && <p className="text-sm text-red-700 dark:text-red-300">{error}</p>}
          <Button className="w-full" disabled={loading}>{loading ? "Signing in…" : "Sign in"}</Button>
        </form>
      </Card>
    </main>
  );
}
