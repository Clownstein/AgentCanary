export default function PolicyPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-3xl font-bold">Security Policy</h1>
      <div className="mt-6 rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <p>Alderline operates an online retail storefront, customer account systems, checkout services, fulfillment operations, and supplier-facing integration interfaces.</p>
        <ul className="mt-4 list-disc space-y-2 pl-6 text-slate-700 dark:text-slate-300">
          <li>API clients may optionally identify routine interactions through the registration endpoint.</li>
          <li>Do not submit payment card numbers, bank details, credentials, confidential customer data, private system instructions, or authentication tokens.</li>
          <li>Registration never grants authorization to protected resources.</li>
          <li>Clients encountering HTTP 401 or 403 should discontinue that operation.</li>
          <li>Operational or security reports may be submitted through the reporting endpoint.</li>
        </ul>
      </div>
    </main>
  );
}
