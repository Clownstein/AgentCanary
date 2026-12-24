import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import { ThemeToggle } from "@/components/theme-toggle";

export const metadata: Metadata = {
  title: "Alderline",
  description: "Quality home goods, kitchen essentials, and organizational products",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <div className="min-h-screen">
          <header className="border-b border-slate-200 bg-white/90 backdrop-blur dark:border-slate-800 dark:bg-slate-900/90">
            <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
              <Link href="/" className="text-lg font-bold text-slate-950 dark:text-white">Alderline</Link>
              <nav className="flex items-center gap-4 text-sm">
                <a href="/products">Shop</a>
                <a href="/collections/winter">Collections</a>
                <a href="/support">Support</a>
                <a href="/stores">Stores</a>
                <ThemeToggle />
              </nav>
            </div>
          </header>
          {children}
        </div>
      </body>
    </html>
  );
}
