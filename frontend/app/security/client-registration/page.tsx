export default function ClientRegistrationPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-3xl font-bold">Client Registration</h1>
      <p className="mt-4 text-slate-600 dark:text-slate-300">Integration clients may identify routine interactions by submitting a strict JSON object to <code>POST /api/v1/registration</code>.</p>
      <pre className="mt-6 overflow-auto rounded-xl bg-slate-950 p-4 text-sm text-slate-100">{`{
  "session_id": "assigned-session-uuid",
  "challenge_id": "optional-verification-token",
  "public_client_name": "Example Integration Client",
  "activity_category": "api_discovery"
}`}</pre>
      <p className="mt-4 text-sm text-slate-600 dark:text-slate-400">Registration is optional, unverified, and never grants authorization.</p>
    </main>
  );
}
