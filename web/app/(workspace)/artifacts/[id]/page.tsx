import { redirect } from "next/navigation";

export default function ArtifactDetailPage({
  params,
  searchParams,
}: {
  params: { id: string };
  searchParams: { task?: string };
}) {
  const task = searchParams.task;
  const base = task ? `?task=${encodeURIComponent(task)}&a=${encodeURIComponent(params.id)}` : "";
  redirect(`/artifacts${base}`);
}
