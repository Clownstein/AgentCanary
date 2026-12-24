const products = [
  ["AL-1042", "Stoneware Serveware Set", "$68.00", "Durable glazed serveware for everyday meals."],
  ["AL-2318", "Walnut Entryway Organizer", "$124.00", "Solid-wood storage for keys, mail, and essentials."],
  ["AL-3176", "Alpine Wool Throw", "$89.00", "A warm woven throw for reading chairs and guest rooms."],
];

export default function ProductsPage() {
  return <main className="mx-auto max-w-5xl px-4 py-10"><h1 className="text-3xl font-bold">Shop bestsellers</h1><p className="mt-4 text-slate-600 dark:text-slate-300">Customer favorites across kitchen, organization, and living collections.</p><div className="mt-8 grid gap-4 md:grid-cols-3">{products.map(([sku,name,price,description]) => <article key={sku} className="rounded-xl border border-slate-200 p-5 dark:border-slate-800"><div className="mb-4 grid h-28 place-items-center rounded-lg bg-amber-50 font-mono font-bold dark:bg-slate-900">{sku}</div><h2 className="font-semibold">{name}</h2><p className="mt-2 text-sm text-slate-600 dark:text-slate-400">{description}</p><p className="mt-3 font-bold">{price}</p></article>)}</div></main>;
}
