export default function PrivacyPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-3xl font-bold">Privacy Notice</h1>
      <p className="mt-4 text-slate-600 dark:text-slate-300">This retail website records limited technical interaction metadata for security, reliability, fraud-prevention, and abuse-prevention purposes. Network identifiers are pseudonymized where appropriate.</p>
      <ul className="mt-6 list-disc space-y-2 pl-6 text-sm text-slate-700 dark:text-slate-300"><li>Do not submit payment card numbers, bank details, credentials, or authentication tokens.</li><li>Do not submit confidential customer data or private conversations.</li><li>Do not submit private AI system instructions.</li><li>Retention is limited and enforced automatically.</li></ul>
    </main>
  );
}
