"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { apiFetch, logout } from "@/lib/api";
import { Button } from "@/components/ui/button";

const links = [
  ["Dashboard", "/admin/dashboard"],
  ["Sessions", "/admin/sessions"],
  ["Agents", "/admin/agents"],
  ["Clusters", "/admin/clusters"],
  ["Events", "/admin/events"],
  ["Experiments", "/admin/experiments"],
  ["Alerts", "/admin/alerts"],
  ["Settings", "/admin/settings"],
] as const;

export function AdminFrame({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [ready, setReady] = useState(false);
  const [email, setEmail] = useState("");

  useEffect(() => {
    if (pathname === "/admin/login") {
      setReady(true);
      return;
    }
    apiFetch<{ email: string }>("/api/v1/admin/me")
      .then((user) => {
        setEmail(user.email);
        setReady(true);
      })
      .catch(() => router.replace("/admin/login"));
  }, [pathname, router]);

  if (pathname === "/admin/login") return <>{children}</>;
  if (!ready) return <main className="mx-auto max-w-7xl px-4 py-10">Loading administrative session…</main>;

  async function signOut() {
    await logout();
    router.replace("/admin/login");
  }

  return (
    <div className="mx-auto grid max-w-7xl gap-6 px-4 py-6 lg:grid-cols-[220px_1fr]">
      <aside className="h-fit rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <p className="truncate text-xs text-slate-500 dark:text-slate-400">{email}</p>
        <nav className="mt-4 flex flex-col gap-1">
          {links.map(([label, href]) => (
            <a key={href} href={href} className={`rounded-md px-3 py-2 text-sm font-medium ${pathname.startsWith(href) ? "bg-sky-100 text-sky-900 dark:bg-sky-950 dark:text-sky-100" : "text-slate-700 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"}`}>{label}</a>
          ))}
        </nav>
        <Button variant="secondary" className="mt-4 w-full" onClick={signOut}>Sign out</Button>
      </aside>
      <section>{children}</section>
    </div>
  );
}
