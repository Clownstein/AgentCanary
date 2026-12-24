import { SessionDetailView } from "@/dashboards/session-detail";

export default async function SessionDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <SessionDetailView id={id} />;
}
