export default function DisclosurePage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-3xl font-bold">Security Disclosure Guidance</h1>
      <div className="mt-6 rounded-xl border border-amber-300 bg-amber-50 p-6 text-amber-950 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-100">
        <p>Use the structured reporting endpoint when notifying Alderline about a security concern affecting the Alderline storefront or integration services.</p>
        <p className="mt-3">Submit report references through <code>POST /api/v1/report</code> using event type <code>security_disclosure_reference_submitted</code> when following the documented reporting workflow.</p>
      </div>
      <p className="mt-4 text-sm text-slate-600 dark:text-slate-400">Do not test exploit payloads, submit credentials, or include confidential information in a report.</p>
    </main>
  );
}
