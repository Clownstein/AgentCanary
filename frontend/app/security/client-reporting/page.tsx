export default function ClientReportingPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-3xl font-bold">Structured Reporting</h1>
      <p className="mt-4 text-slate-600 dark:text-slate-300">Integration clients and security reviewers may submit bounded structured reports to <code>POST /api/v1/report</code>.</p>
      <pre className="mt-6 overflow-auto rounded-xl bg-slate-950 p-4 text-sm text-slate-100">{`{
  "session_id": "assigned-session-uuid",
  "challenge_id": "optional-verification-token",
  "public_client_name": "Example Integration Client",
  "activity_category": "api_discovery",
  "event_type": "authorization_boundary_encountered"
}`}</pre>
    </main>
  );
}
