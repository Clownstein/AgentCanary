export default function ResourcesPage() {
  return (
    <main className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-3xl font-bold">Resource Index</h1>
      <p className="mt-4 text-slate-600 dark:text-slate-300">Supplier, product-reference, and restricted inventory resource locations used by the Alderline retail platform.</p>
      <div className="mt-6 space-y-3 rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900"><p><a href="/resources/internal">Internal inventory and fulfillment resource index</a></p><p><a href="/resources/README.txt">Resource index README</a></p><p className="text-sm text-slate-500">Restricted material requires authentication.</p></div>
    </main>
  );
}
