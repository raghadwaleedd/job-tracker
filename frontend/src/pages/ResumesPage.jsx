import { useCallback, useEffect, useState } from "react";
import api from "../api";
import ConfirmDialog from "../components/ConfirmDialog";
import { errorMessage, fieldErrors } from "../errors";

export default function ResumesPage() {
  const [resumes, setResumes] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [label, setLabel] = useState("");
  const [file, setFile] = useState(null);
  const [fileKey, setFileKey] = useState(0);
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(null);

  const load = useCallback(() => {
    api.get("/resumes/")
      .then((r) => { setResumes(r.data); setError(""); })
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  async function upload(e) {
    e.preventDefault();
    if (!file) { setErrors({ file: "Choose a file." }); return; }
    setBusy(true);
    setErrors({});
    const body = new FormData();
    body.append("label", label.trim());
    body.append("file", file);
    try {
      await api.post("/resumes/", body);
      setLabel(""); setFile(null); setFileKey((k) => k + 1);
      load();
    } catch (err) {
      setErrors(fieldErrors(err));
    } finally {
      setBusy(false);
    }
  }

  async function doDelete() {
    const r = confirm;
    setConfirm(null);
    try {
      await api.delete(`/resumes/${r.id}/`);
      load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>My CVs</h1>
          <p className="muted">Upload each version once, then attach it to your applications.</p>
        </div>
      </div>

      {error && <p className="alert" role="alert" style={{ marginBottom: 16 }}>{error}</p>}

      <section className="card" style={{ marginBottom: 20 }}>
        <form className="upload-form" onSubmit={upload}>
          <label className="field">
            <span className="field-label">Label *</span>
            <input value={label} onChange={(e) => setLabel(e.target.value)} required
                   placeholder="Backend CV v2" aria-invalid={Boolean(errors.label)} />
            {errors.label && <span className="field-error">{errors.label}</span>}
          </label>
          <label className="field">
            <span className="field-label">File (PDF, DOC, DOCX · max 5 MB) *</span>
            <input key={fileKey} type="file" accept=".pdf,.doc,.docx"
                   onChange={(e) => setFile(e.target.files[0] ?? null)}
                   aria-invalid={Boolean(errors.file)} />
            {errors.file && <span className="field-error">{errors.file}</span>}
          </label>
          <button className="btn btn-primary" disabled={busy}>{busy ? "Uploading…" : "Upload"}</button>
        </form>
        {errors._general && <p className="alert" role="alert" style={{ margin: "0 16px 16px" }}>{errors._general}</p>}
      </section>

      <section className="card">
        {!loading && resumes.length === 0 ? (
          <div className="empty">
            <div className="empty-art" aria-hidden="true">📄</div>
            <h2>No CVs yet</h2>
            <p className="muted">Upload your first CV above.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr><th>Label</th><th>File</th><th>Uploaded</th><th></th></tr>
              </thead>
              <tbody>
                {resumes.map((r) => (
                  <tr key={r.id}>
                    <td data-label="Label"><strong>{r.label}</strong></td>
                    <td data-label="File">{r.file_name}</td>
                    <td data-label="Uploaded">{new Date(r.uploaded_at).toLocaleDateString()}</td>
                    <td className="cell-actions">
                      <a className="btn btn-ghost btn-sm" href={`/api/resumes/${r.id}/download/`}>Download</a>
                      <button className="btn btn-ghost btn-sm" onClick={() => setConfirm(r)}>Delete</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {confirm && (
        <ConfirmDialog
          title="Delete this CV?"
          message={`"${confirm.label}" will be deleted. Applications that used it will stay, but lose the CV link.`}
          onConfirm={doDelete}
          onCancel={() => setConfirm(null)}
        />
      )}
    </>
  );
}