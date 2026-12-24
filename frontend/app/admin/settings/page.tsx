"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";

export default function SettingsPage() {
  const [settingsText, setSettingsText] = useState("{}");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  function load() {
    apiFetch<{ settings: Record<string, unknown> }>("/api/v1/admin/settings")
      .then((data) => setSettingsText(JSON.stringify(data.settings, null, 2)))
      .catch((err) => setError(err.message));
  }
  useEffect(load, []);

  async function save() {
    setError(""); setMessage("");
    try {
      await apiFetch("/api/v1/admin/settings", { method: "PATCH", body: JSON.stringify({ settings: JSON.parse(settingsText) }) });
      setMessage("Settings saved.");
      load();
    } catch (err) { setError(err instanceof Error ? err.message : "save failed"); }
  }

  async function emergencyStop() {
    if (!window.confirm("Suspend public site access now?")) return;
    setError(""); setMessage("");
    try {
      await apiFetch("/api/v1/admin/emergency-stop", { method: "POST", body: JSON.stringify({}) });
      setMessage("Public site access suspended.");
      load();
    } catch (err) { setError(err instanceof Error ? err.message : "emergency stop failed"); }
  }

  return (
    <div className="space-y-6">
      <div><h1 className="text-2xl font-bold">Research settings and emergency controls</h1><p className="text-sm text-slate-600 dark:text-slate-400">Administrative changes are audited and CSRF protected.</p></div>
      {error && <p className="text-red-700 dark:text-red-300">{error}</p>}
      {message && <p className="text-emerald-700 dark:text-emerald-300">{message}</p>}
      <Card><CardTitle>Emergency controls</CardTitle><CardDescription>Immediately suspend public interaction surfaces while preserving administrative access and evidence.</CardDescription><Button variant="danger" className="mt-4" onClick={emergencyStop}>Emergency stop</Button></Card>
      <Card><CardTitle>Editable settings</CardTitle><CardDescription>Includes policy text, disabled endpoints, retention mode, rate limits, and risk weights.</CardDescription><Textarea rows={22} value={settingsText} onChange={(event) => setSettingsText(event.target.value)} className="mt-4" /><Button className="mt-4" onClick={save}>Save settings</Button></Card>
    </div>
  );
}
