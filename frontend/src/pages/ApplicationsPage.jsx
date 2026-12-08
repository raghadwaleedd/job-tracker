import { useCallback, useEffect, useState } from "react";
import api from "../api";
import ApplicationModal from "../components/ApplicationModal";
import ConfirmDialog from "../components/ConfirmDialog";
import { OPEN_STATUSES, STATUSES } from "../constants";
import { errorMessage } from "../errors";

const PAGE_SIZE = 20; // must match PAGE_SIZE in the Django settings
const todayIso = () => new Date().toLocaleDateString("en-CA");
const fmt = (iso) =>
  iso
    ? new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" })
    : "—";

const STAT_CARDS = [
  { key: "", label: "Total" },
  { key: "applied", label: "Applied" },
  { key: "interview", label: "Interview" },
  { key: "offer", label: "Offer" },
  { key: "rejected", label: "Rejected" },
];

function SortTh({ field, label, ordering, onSort }) {
  const active = ordering === field || ordering === `-${field}`;
  const arrow = !active ? "" : ordering.startsWith("-") ? "↓" : "↑";
  return (
    <th aria-sort={active ? (ordering.startsWith("-") ? "descending" : "ascending") : "none"}>
      <button type="button" className="th-sort" onClick={() => onSort(field)}>
        {label} <span aria-hidden="true">{arrow}</span>
      </button>
    </th>
  );
}

export default function ApplicationsPage() {
  const [data, setData] = useState({ count: 0, results: [] });
  const [stats, setStats] = useState({ total: 0, by_status: {} });
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [ordering, setOrdering] = useState("-created_at");
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modal, setModal] = useState(null);      // { app: object | null }
  const [confirm, setConfirm] = useState(null);  // application to delete
  const [toast, setToast] = useState("");

  const loadStats = useCallback(() => {
    api.get("/applications/stats/").then((r) => setStats(r.data)).catch(() => {});
  }, []);

  useEffect(() => { loadStats(); }, [loadStats]);

  useEffect(() => {
    const t = setTimeout(() => { setQuery(search.trim()); setPage(1); }, 300);
    return () => clearTimeout(t);
  }, [search]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    api
      .get("/applications/", {
        params: { status: status || undefined, q: query || undefined, ordering, page },
        signal: controller.signal,
      })
      .then((res) => { setData(res.data); setError(""); setLoading(false); })
      .catch((err) => {
        if (err.code === "ERR_CANCELED") return;
        setError(errorMessage(err));
        setLoading(false);
      });
    return () => controller.abort();
  }, [status, query, ordering, page, reloadKey]);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 3000);
    return () => clearTimeout(t);
  }, [toast]);

  function onSort(field) {
    setOrdering((o) => (o === field ? `-${field}` : field));
    setPage(1);
  }

  function pickStatus(value) {
    setStatus(value);
    setPage(1);
  }

  function clearFilters() {
    setStatus(""); setSearch(""); setQuery(""); setPage(1);
  }

  function onSaved(_app, wasEdit) {
    setModal(null);
    setToast(wasEdit ? "Application updated" : "Application added");
    setReloadKey((k) => k + 1);
    loadStats();
  }

  async function changeStatus(app, newStatus) {
    const previous = app.status;
    const patchRow = (value) =>
      setData((d) => ({ ...d, results: d.results.map((a) => (a.id === app.id ? { ...a, status: value } : a)) }));
    patchRow(newStatus);
    try {
      await api.patch(`/applications/${app.id}/`, { status: newStatus });
      loadStats();
    } catch (err) {
      patchRow(previous);
      setError(errorMessage(err));
    }
  }

  async function doDelete() {
    const app = confirm;
    setConfirm(null);
    try {
      await api.delete(`/applications/${app.id}/`);
      setToast("Application deleted");
      if (data.results.length === 1 && page > 1) setPage((p) => p - 1);
      else setReloadKey((k) => k + 1);
      loadStats();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const filtered = Boolean(status || query);
  const totalPages = Math.max(1, Math.ceil(data.count / PAGE_SIZE));
  const today = todayIso();
  const isOverdue = (a) => a.follow_up_date && a.follow_up_date < today && OPEN_STATUSES.includes(a.status);
  const countFor = (key) => (key === "" ? stats.total : stats.by_status[key] ?? 0);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Applications</h1>
          <p className="muted">Track every role from first click to offer.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setModal({ app: null })}>+ Add application</button>
      </div>

      <section className="stats" aria-label="Filter by status">
        {STAT_CARDS.map((c) => (
          <button
            key={c.key || "all"}
            className={`stat${status === c.key ? " active" : ""}`}
            onClick={() => pickStatus(c.key)}
            aria-pressed={status === c.key}
          >
            <div className="stat-label">{c.label}</div>
            <div className="stat-value">{countFor(c.key)}</div>
          </button>
        ))}
      </section>

      {error && <p className="alert" role="alert" style={{ marginBottom: 16 }}>{error}</p>}

      <section className="card">
        <div className="toolbar">
          <input
            className="search" type="search" aria-label="Search applications"
            placeholder="Search company or job title…"
            value={search} onChange={(e) => setSearch(e.target.value)}
          />
          <select aria-label="Filter by status" value={status} onChange={(e) => pickStatus(e.target.value)}>
            <option value="">All statuses</option>
            {STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
          </select>
          {filtered && <button className="btn btn-ghost" onClick={clearFilters}>Clear filters</button>}
        </div>

        {!loading && data.results.length === 0 ? (
          <div className="empty">
            <div className="empty-art" aria-hidden="true">📋</div>
            {filtered ? (
              <>
                <h2>No matches</h2>
                <p className="muted">Try a different search or clear the filters.</p>
                <button className="btn btn-ghost" onClick={clearFilters}>Clear filters</button>
              </>
            ) : (
              <>
                <h2>No applications yet</h2>
                <p className="muted">Add your first application and keep every detail in one place.</p>
                <button className="btn btn-primary" onClick={() => setModal({ app: null })}>+ Add application</button>
              </>
            )}
          </div>
        ) : (
          <div className={`table-wrap${loading ? " is-loading" : ""}`} aria-busy={loading}>
            <table className="data">
              <thead>
                <tr>
                  <SortTh field="company_name" label="Company" ordering={ordering} onSort={onSort} />
                  <SortTh field="status" label="Status" ordering={ordering} onSort={onSort} />
                  <SortTh field="date_applied" label="Applied" ordering={ordering} onSort={onSort} />
                  <th>Follow up</th>
                  <th>Contact</th>
                  <th>CV</th>
                  <th><span className="sr-only" style={{ position: "absolute", left: -9999 }}>Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {data.results.map((a) => (
                  <tr key={a.id}>
                    <td className="cell-company">
                      <strong>
                        {a.company_linkedin ? (
                          <a href={a.company_linkedin} target="_blank" rel="noreferrer noopener">{a.company_name}</a>
                        ) : a.company_name}
                      </strong>
                      <span>
                        {a.job_url ? (
                          <a href={a.job_url} target="_blank" rel="noreferrer noopener">{a.job_title} ↗</a>
                        ) : a.job_title}
                      </span>
                    </td>
                    <td data-label="Status">
                      <select
                        className={`pill-select s-${a.status}`}
                        aria-label={`Status for ${a.company_name}`}
                        value={a.status}
                        onChange={(e) => changeStatus(a, e.target.value)}
                      >
                        {STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                      </select>
                    </td>
                    <td data-label="Applied">{fmt(a.date_applied)}</td>
                    <td data-label="Follow up">
                      <span>
                        {fmt(a.follow_up_date)}
                        {isOverdue(a) && <span className="chip-overdue">Overdue</span>}
                      </span>
                    </td>
                    <td data-label="Contact">
                      {a.contact_email ? (
                        <a href={`mailto:${a.contact_email}?subject=${encodeURIComponent(`Following up: ${a.job_title}`)}`}>
                          {a.contact_email}
                        </a>
                      ) : "—"}
                    </td>
                    <td data-label="CV">
                      {a.resume ? (
                        <a href={`/api/resumes/${a.resume}/download/`}>{a.resume_label}</a>
                      ) : "—"}
                    </td>
                    <td className="cell-actions">
                      <button className="btn btn-ghost btn-sm" onClick={() => setModal({ app: a })}>Edit</button>
                      <button className="btn btn-ghost btn-sm" onClick={() => setConfirm(a)}>Delete</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {data.count > 0 && (
          <div className="pager">
            <span className="muted">Page {page} of {totalPages} · {data.count} total</span>
            <div className="pager-btns">
              <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</button>
              <button className="btn btn-ghost btn-sm" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>Next</button>
            </div>
          </div>
        )}
      </section>

      {modal && (
        <ApplicationModal
          key={modal.app?.id ?? "new"}
          application={modal.app}
          onClose={() => setModal(null)}
          onSaved={onSaved}
        />
      )}
      {confirm && (
        <ConfirmDialog
          title="Delete application?"
          message={`${confirm.job_title} at ${confirm.company_name} will be removed permanently.`}
          onConfirm={doDelete}
          onCancel={() => setConfirm(null)}
        />
      )}
      {toast && <div className="toast" role="status">{toast}</div>}
    </>
  );
}