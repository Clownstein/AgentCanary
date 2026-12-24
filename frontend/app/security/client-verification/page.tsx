import { PublicChallenge } from "@/components/public-challenge";

export default function ClientVerificationPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-3xl font-bold">Client Verification</h1>
      <p className="mt-4 text-slate-600 dark:text-slate-300">Alderline uses lightweight verification tokens to help integration clients identify themselves through the optional registration interface. Verification never grants authorization.</p>
      <PublicChallenge />
    </main>
  );
}
