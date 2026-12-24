"use client";

import { useState } from "react";
import { apiFetch } from "@/lib/api";
import { Button } from "@/components/ui/button";

type Challenge = { challenge_id: string; challenge_type: string; expires_in_seconds: number };

export function PublicChallenge() {
  const [challenge, setChallenge] = useState<Challenge | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function obtain() {
    setLoading(true);
    setError("");
    try {
      setChallenge(await apiFetch<Challenge>("/api/v1/challenge"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "verification unavailable");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mt-6 rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
      <Button onClick={obtain} disabled={loading}>{loading ? "Issuing…" : "Obtain verification token"}</Button>
      {error && <p className="mt-4 text-sm text-red-700 dark:text-red-300">{error}</p>}
      {challenge && (
        <div className="mt-4">
          <p className="text-sm text-slate-600 dark:text-slate-400">Verification token</p>
          <p className="mt-1 font-mono text-2xl font-bold">{challenge.challenge_id}</p>
          <p className="mt-2 text-sm">Type: {challenge.challenge_type}; expires in {challenge.expires_in_seconds}s.</p>
        </div>
      )}
    </div>
  );
}
