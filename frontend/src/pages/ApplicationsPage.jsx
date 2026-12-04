import { useEffect, useState } from "react";
import api from "../api";
import { useAuth } from "../AuthContext";
import { STATUSES } from "../constants";
import { errorMessage } from "../errors";

const PAGE_SIZE = 20; // must match PAGE_SIZE in the Django settings

function SortableTh({ field, label, ordering, onSort }) {
  const active = ordering === field || ordering === `-${field}`;
  const arrow = !active ? "" : ordering.startsWith("-") ? " ▼" : " ▲";
  return (
    <th>
      <button
        type="button"
        onClick={() => onSort(field)}
        style={{ background: "none", border: "none", cursor: "pointer", font: "inherit", fontWeight: 600 }}
      >
        {label}{arrow}
      </button>
    </th>
  );
}

export default function ApplicationsPage() {
  const { user, logout } = useAuth();
  const [data, setData] = useState({ count: 0, results: [] });
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [ordering, setOrdering] = useState("-created_at");
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // wait 300 ms after typing before searching
  useEffect(() => {
    const t = setTimeout(() => {
      setQuery(search.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [search]);

  // load the list whenever a filter, the sort, the page, or reloadKey changes
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    api
      .get("/applications/", {
        params: { status: status || undefined, q: query || undefined, ordering, page },
        signal: controller.signal,
      })
      .then((res) => {
        setData(res.data);
        setError("");
        setLoading(false);
      })
      .catch((err) => {
        if (err.code === "ERR_CANCELED") return;
        setError(errorMessage(err));
        setLoading(false);
      });
    return () => controller.abort();
  }, [status, query, ordering, page, reloadKey]);

  function onSort(field) {
    setOrdering((o) => (o === field ? `-${field}` : field));
    setPage(1);
  }

  async function changeStatus(app, newStatus) {
    const previous = app.status;
    const patchRow = (value) =>
      setData((d) => ({
        ...d,
        results: d.results.map((a) => (a.id === app.id ? { ...a, status: value } : a)),
      }));
    patchRow(newStatus); // show the change immediately
    try {
      await api.patch(`/applications/${app.id}/`, { status: newStatus });
    } catch (err) {
      patchRow(previous); // put it back if the server refused
      setError(errorMessage(err));
    }
  }

  async function remove(app) {
    if (!window.confirm(`Delete "${app.job_title}" at ${app.company_name}?`)) return;
    try {
      await api.delete(`/applications/${app.id}/`);
      if (data.results.length === 1 && page > 1) setPage((p) => p - 1);
      else setReloadKey((k) => k + 1);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const totalPages = Math.max(1, Math.ceil(data.count / PAGE_SIZE));

  return (
    <main style={{ maxWidth: 1000, margin: "2rem auto", padding: "0 1rem" }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <h1>My applications</h1>
        <div>
          <span style={{ marginRight: 12 }}>{user.email}</span>
          <button onClick={logout}>Log out</button>
        </div>
      </header>

      <div style={{ display: "flex", gap: 12, margin: "1rem 0" }}>
        <input
          type="search"
          placeholder="Search company or job title"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{ flex: 1 }}
        />
        <select
          value={status}
          onChange={(e) => { setStatus(e.target.value); setPage(1); }}
        >
          <option value="">All statuses</option>
          {STATUSES.map((s) => (
            <option key={s.value} value={s.value}>{s.label}</option>
          ))}
        </select>
      </div>

      {error && <p role="alert" style={{ color: "crimson", whiteSpace: "pre-line" }}>{error}</p>}

      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr style={{ textAlign: "left" }}>
            <SortableTh field="company_name" label="Company" ordering={ordering} onSort={onSort} />
            <th>Job</th>
            <SortableTh field="status" label="Status" ordering={ordering} onSort={onSort} />
            <SortableTh field="date_applied" label="Applied" ordering={ordering} onSort={onSort} />
            <th>Follow up</th>
            <th>Contact</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {!loading && data.results.length === 0 && (
            <tr>
              <td colSpan={7} style={{ padding: "1.5rem 0", textAlign: "center" }}>
                {status || query
                  ? "No applications match these filters."
                  : "No applications yet."}
              </td>
            </tr>
          )}
          {data.results.map((a) => (
            <tr key={a.id} style={{ borderTop: "1px solid #8884" }}>
              <td>
                {a.job_url ? (
                  <a href={a.job_url} target="_blank" rel="noreferrer noopener">{a.company_name}</a>
                ) : (
                  a.company_name
                )}
              </td>
              <td>{a.job_title}</td>
              <td>
                <select value={a.status} onChange={(e) => changeStatus(a, e.target.value)}>
                  {STATUSES.map((s) => (
                    <option key={s.value} value={s.value}>{s.label}</option>
                  ))}
                </select>
              </td>
              <td>{a.date_applied}</td>
              <td>{a.follow_up_date || "-"}</td>
              <td>
                {a.contact_email ? (
                  <a
                    href={`mailto:${a.contact_email}?subject=${encodeURIComponent(
                      `Following up: ${a.job_title}`
                    )}`}
                  >
                    {a.contact_email}
                  </a>
                ) : (
                  "-"
                )}
              </td>
              <td>
                <button onClick={() => remove(a)}>Delete</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {loading && <p>Loading...</p>}

      <nav style={{ display: "flex", gap: 12, alignItems: "center", marginTop: "1rem" }}>
        <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</button>
        <span>Page {page} of {totalPages} ({data.count} total)</span>
        <button disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>Next</button>
      </nav>
    </main>
  );
}