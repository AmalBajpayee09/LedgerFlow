import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, money } from "../api";
import { Empty, ErrorNote, PageTitle, Panel, Pill, Stat } from "../components/Shell";

type AssignmentFilter = "all" | "mine" | "unassigned";
type Me = { id: string; permissions: string[] };
type Assignee = { id: string; full_name: string };
type CaseRow = {
  id: string;
  case_key: string;
  root_cause: string;
  severity: string;
  workflow_status: string;
  currency: string;
  amount_at_risk: string;
  opened_at: string;
  assigned_to: string | null;
  assignee_name: string | null;
  sla_status: "breached" | "due_soon" | "on_track";
  due_at: string;
};
type Queue = {
  as_of: string;
  page: number;
  page_size: number;
  total: number;
  items: CaseRow[];
  summary: { active: number; breached: number; unassigned: number };
};

function formatDeadline(value: string) {
  return new Date(value).toLocaleString("en-GB", {
    dateStyle: "medium", timeStyle: "short", timeZone: "UTC",
  }) + " UTC";
}

export function WorkQueuePage() {
  const queryClient = useQueryClient();
  const [assignment, setAssignment] = useState<AssignmentFilter>("all");
  const [overdue, setOverdue] = useState(false);
  const [page, setPage] = useState(1);
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<Me>("/api/v1/auth/me") });
  const canInvestigate = me.data?.permissions.includes("investigate") ?? false;
  const canManage = Boolean(me.data?.permissions.some((permission) => permission === "approve" || permission === "admin"));
  const assignees = useQuery({
    queryKey: ["work-queue-assignees"],
    enabled: canManage,
    queryFn: () => api<{ items: Assignee[] }>("/api/v1/work-queue/assignees"),
  });
  const queue = useQuery({
    queryKey: ["work-queue", assignment, overdue, page],
    queryFn: () => api<Queue>(`/api/v1/work-queue?page=${page}&page_size=25&assignment=${assignment}&overdue_only=${overdue}`),
    refetchInterval: 60_000,
  });
  const assign = useMutation({
    mutationFn: ({ caseId, assigneeId }: { caseId: string; assigneeId: string | null }) =>
      api(`/api/v1/exceptions/${caseId}/assignment`, {
        method: "PUT", body: JSON.stringify({ assignee_id: assigneeId, reason: "Updated from work queue" }),
      }),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["work-queue"] }),
        queryClient.invalidateQueries({ queryKey: ["case"] }),
        queryClient.invalidateQueries({ queryKey: ["revenue-cases"] }),
        queryClient.invalidateQueries({ queryKey: ["audit"] }),
      ]);
    },
  });
  const data = queue.data;
  const pageCount = Math.max(1, Math.ceil((data?.total ?? 0) / (data?.page_size ?? 25)));

  return (
    <div>
      <PageTitle title="Exception work queue" detail="Prioritize active reconciliation exceptions by deadline, severity and age. Operational targets: high 24 hours, medium 72 hours, low 7 days from case opening." />
      {queue.isError ? <ErrorNote message={(queue.error as Error).message} /> : null}
      {assign.isError ? <div className="mb-4" role="alert"><ErrorNote message={(assign.error as Error).message} /></div> : null}
      {assignees.isError ? <div className="mb-4"><ErrorNote message="Could not load eligible investigators. Refresh to retry." /></div> : null}
      <div className="mb-4 grid gap-3 sm:grid-cols-3">
        <Stat label="Active cases" value={data ? String(data.summary.active) : "—"} note="Selected assignment scope" />
        <Stat label="SLA breached" value={data ? String(data.summary.breached) : "—"} note="At or past target deadline" />
        <Stat label="Unassigned" value={data ? String(data.summary.unassigned) : "—"} note="Needs an investigator" />
      </div>
      <Panel>
        <div className="flex flex-wrap items-end gap-4 border-b border-line p-4">
          <label className="text-sm">Assignment
            <select className="mt-1 block rounded-md border border-line px-3 py-2" value={assignment} onChange={(e) => { setAssignment(e.target.value as AssignmentFilter); setPage(1); }}>
              <option value="all">All cases</option><option value="mine">Assigned to me</option><option value="unassigned">Unassigned</option>
            </select>
          </label>
          <label className="flex items-center gap-2 py-2 text-sm">
            <input type="checkbox" checked={overdue} onChange={(e) => { setOverdue(e.target.checked); setPage(1); }} />
            Breached only
          </label>
          <button className="ml-auto rounded-md border border-line px-3 py-2 text-sm disabled:opacity-60" onClick={() => queue.refetch()} disabled={queue.isFetching}>Refresh</button>
        </div>
        {queue.isLoading ? <Empty>Loading work queue…</Empty> : null}
        {data && !data.items.length ? <Empty>No active cases match these filters.</Empty> : null}
        {data?.items.length ? (
          <div className="overflow-x-auto">
            <table>
              <thead><tr><th>Case</th><th>Severity</th><th>Exposure</th><th>SLA / deadline</th><th>Owner</th><th>Action</th></tr></thead>
              <tbody>
                {data.items.map((row) => (
                  <tr key={row.id}>
                    <td><div className="font-medium">{row.root_cause.replaceAll("_", " ")}</div><div className="mt-1 text-xs text-stone-500">{row.workflow_status.replaceAll("_", " ")} · {row.id.slice(0, 8)}</div></td>
                    <td><Pill tone={row.severity === "high" ? "bad" : row.severity === "medium" ? "warn" : "neutral"}>{row.severity}</Pill></td>
                    <td className="num">{money(row.amount_at_risk, row.currency)}</td>
                    <td><Pill tone={row.sla_status === "breached" ? "bad" : row.sla_status === "due_soon" ? "warn" : "good"}>{row.sla_status.replaceAll("_", " ")}</Pill><div className="mt-1 whitespace-nowrap text-xs text-stone-500">{formatDeadline(row.due_at)}</div></td>
                    <td>{row.assignee_name ?? (row.assigned_to ? "Assigned" : "Unassigned")}</td>
                    <td>{canManage && assignees.data ? (
                      <AssignmentControl key={`${row.id}:${row.assigned_to}`} row={row} assignees={assignees.data.items} pending={assign.isPending} onAssign={(id) => assign.mutate({ caseId: row.id, assigneeId: id })} />
                    ) : canInvestigate && (!row.assigned_to || row.assigned_to === me.data?.id) ? (
                      <button className="whitespace-nowrap rounded-md border border-line px-3 py-2 text-sm disabled:opacity-60" disabled={assign.isPending} onClick={() => assign.mutate({ caseId: row.id, assigneeId: row.assigned_to ? null : me.data!.id })}>
                        {row.assigned_to ? "Release" : "Claim"}
                      </button>
                    ) : <span className="text-xs text-stone-500">Read only</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
        {data ? (
          <div className="flex flex-wrap items-center justify-between gap-2 p-4 text-sm">
            <button className="rounded-md border border-line px-3 py-1 disabled:opacity-40" disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</button>
            <span className="num">Page {page} of {pageCount} · {data.total} cases</span>
            <button className="rounded-md border border-line px-3 py-1 disabled:opacity-40" disabled={page >= pageCount} onClick={() => setPage(page + 1)}>Next</button>
          </div>
        ) : null}
      </Panel>
      {data ? <p className="mt-3 text-xs text-stone-500">Queue assessed {formatDeadline(data.as_of)}. SLA breaches are operational alerts, not confirmed financial losses.</p> : null}
    </div>
  );
}

function AssignmentControl({ row, assignees, pending, onAssign }: { row: CaseRow; assignees: Assignee[]; pending: boolean; onAssign: (id: string | null) => void }) {
  const [owner, setOwner] = useState(row.assigned_to ?? "");
  const other = row.assigned_to && !assignees.some((person) => person.id === row.assigned_to);
  return (
    <div className="flex flex-wrap items-center gap-2">
      <select aria-label={`Assignee for case ${row.id}`} className="max-w-[180px] rounded-md border border-line px-2 py-1 text-sm" value={owner} onChange={(e) => setOwner(e.target.value)}>
        <option value="">Unassigned</option>
        {other ? <option value={row.assigned_to!} disabled>Current assignee</option> : null}
        {assignees.map((person) => <option key={person.id} value={person.id}>{person.full_name}</option>)}
      </select>
      <button className="rounded-md bg-teal px-3 py-1 text-sm text-white disabled:opacity-40" disabled={pending || owner === (row.assigned_to ?? "")} onClick={() => onAssign(owner || null)}>Save</button>
    </div>
  );
}
