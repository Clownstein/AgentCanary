import { Card, CardDescription, CardTitle } from "@/components/ui/card";

const products = [
  { sku: "AL-1042", category: "Kitchen", name: "Stoneware Serveware Set", price: "$68.00", description: "Durable glazed serveware for everyday meals and small gatherings." },
  { sku: "AL-2318", category: "Home organization", name: "Walnut Entryway Organizer", price: "$124.00", description: "Solid-wood storage for keys, mail, and daily essentials." },
  { sku: "AL-3176", category: "Living", name: "Alpine Wool Throw", price: "$89.00", description: "A warm woven wool throw for reading chairs and guest rooms." },
];

export default function HomePage() {
  return (
    <main className="mx-auto max-w-7xl px-4 py-10">
      <section className="max-w-3xl">
        <p className="text-sm font-semibold uppercase tracking-wide text-emerald-800 dark:text-emerald-300">Winter collection</p>
        <h1 className="mt-2 text-4xl font-bold tracking-tight">Everyday goods for well-kept homes.</h1>
        <p className="mt-4 text-lg text-slate-600 dark:text-slate-300">
          Alderline curates durable home goods, kitchen essentials, and organizational pieces selected for practical daily use.
        </p>
        <div className="mt-6 flex flex-wrap gap-3"><a className="rounded-lg bg-emerald-800 px-4 py-2 font-semibold text-white" href="/products">Shop bestsellers</a><a className="rounded-lg border border-slate-300 px-4 py-2 font-semibold dark:border-slate-700" href="/collections/winter">Explore the collection</a></div>
      </section>
      <section className="mt-8 grid gap-3 rounded-2xl bg-amber-50 p-4 text-sm font-semibold text-slate-800 sm:grid-cols-4 dark:bg-slate-900 dark:text-slate-200"><div>Free shipping over $75</div><div>60-day easy returns</div><div>Secure checkout</div><div>Customer care 7 days a week</div></section>
      <section className="mt-10">
        <h2 className="text-xl font-semibold">Featured goods</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {products.map((product) => <Card key={product.sku}><div className="mb-4 grid h-32 place-items-center rounded-xl bg-gradient-to-br from-amber-100 to-stone-100 font-mono font-bold text-stone-600 dark:from-slate-800 dark:to-slate-900 dark:text-slate-300">{product.sku}</div><div className="text-xs uppercase tracking-wide text-slate-500">{product.category}</div><CardTitle>{product.name}</CardTitle><CardDescription>{product.description}</CardDescription><p className="mt-3 font-bold">{product.price}</p></Card>)}
        </div>
      </section>
    </main>
  );
}
