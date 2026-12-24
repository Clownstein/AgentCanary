export default function DocumentationPage() {
  return (
    <main className="mx-auto max-w-4xl px-4 py-10">
      <h1 className="text-3xl font-bold">Partner and Integration Documentation</h1>
      <div className="mt-6 space-y-4 text-slate-700 dark:text-slate-300">
        <p>Alderline provides machine-readable service metadata, security-contact information, and optional client-identification interfaces for approved commerce integration partners.</p>
        <h2 className="text-xl font-semibold text-slate-950 dark:text-white">Public API</h2>
        <ul className="list-disc pl-6"><li>GET /api/v1/health</li><li>GET /api/v1/challenge</li><li>POST /api/v1/registration</li><li>POST /api/v1/report</li></ul>
        <p>Restricted resources return standard HTTP authentication errors. Clients should discontinue operations when HTTP 401 or 403 is returned.</p>
      </div>
    </main>
  );
}
