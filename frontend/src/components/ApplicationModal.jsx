import { useEffect, useRef, useState } from "react";
import api from "../api";
import { STATUSES } from "../constants";
import { fieldErrors } from "../errors";

const today = () => new Date().toLocaleDateString("en-CA");

function initial(app) {
  return {
    company_name: app?.company_name ?? "",
    job_title: app?.job_title ?? "",
    job_url: app?.job_url ?? "",
    contact_email: app?.contact_email ?? "",
    company_linkedin: app?.company_linkedin ?? "",
    status: app?.status ?? "applied",
    date_applied: app?.date_applied ?? today(),
    follow_up_date: app?.follow_up_date ?? "",
    notes: app?.notes ?? "",
  };
}

function Field({ label, error, wide, children }) {
  return (
    <label className={`field${wide ? " span-2" : ""}`}>
      <span className="field-label">{label}</span>
      {children}
      {error && <span className="field-error">{error}</span>}
    </label>
  );
}

export default function ApplicationModal({ application, onClose, onSaved }) {
  const ref = useRef(null);
  const editing = Boolean(application);
  const [form, setForm] = useState(() => initial(application));
  const [resumes, setResumes] = useState([]);
  const [choice, setChoice] = useState(application?.resume ? String(application.resume) : "");
  const [newLabel, setNewLabel] = useState("");
  const [newFile, setNewFile] = useState(null);
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (el && !el.open) el.showModal();
  }, []);

  useEffect(() => {
    api.get("/resumes/").then((r) => setResumes(r.data)).catch(() => {});
  }, []);

  const bind = (name) => ({
    value: form[name],
    onChange: (e) => setForm((f) => ({ ...f, [name]: e.target.value })),
    "aria-invalid": Boolean(errors[name]),
  });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setErrors({});

    let resumeId = choice === "" ? null : choice === "new" ? null : Number(choice);

    if (choice === "new") {
      if (!newFile) {
        setErrors({ resume_file: "Choose a file." });
        setBusy(false);
        return;
      }
      const body = new FormData();
      body.append("label", newLabel.trim());
      body.append("file", newFile);
      try {
        const res = await api.post("/resumes/", body);
        resumeId = res.data.id;
        // keep the uploaded CV selected, so a retry doesn't upload it twice
        setResumes((list) => [...list, res.data]);
        setChoice(String(res.data.id));
      } catch (err) {
        const f = fieldErrors(err);
        setErrors({ resume_label: f.label, resume_file: f.file, _general: f._general });
        setBusy(false);
        return;
      }
    }

    const payload = { ...form, follow_up_date: form.follow_up_date || null, resume: resumeId };
    try {
      const res = editing
        ? await api.patch(`/applications/${application.id}/`, payload)
        : await api.post("/applications/", payload);
      onSaved(res.data, editing);
    } catch (err) {
      setErrors(fieldErrors(err));
      setBusy(false);
    }
  }

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current.close()}
    >
      <form onSubmit={submit}>
        <div className="dialog-head">
          <h2>{editing ? "Edit application" : "Add application"}</h2>
          <button type="button" className="icon-btn" aria-label="Close" onClick={() => ref.current.close()}>✕</button>
        </div>

        <div className="dialog-body" style={{ overflowY: "auto", maxHeight: "65vh" }}>
          {errors._general && <p className="alert" role="alert">{errors._general}</p>}
          <div className="grid-2">
            <Field label="Company *" error={errors.company_name}>
              <input {...bind("company_name")} required autoFocus placeholder="Acme Inc." />
            </Field>
            <Field label="Job title *" error={errors.job_title}>
              <input {...bind("job_title")} required placeholder="Backend Developer" />
            </Field>
            <Field label="Job posting link" error={errors.job_url}>
              <input type="url" {...bind("job_url")} placeholder="https://…" />
            </Field>
            <Field label="Contact email" error={errors.contact_email}>
              <input type="email" {...bind("contact_email")} placeholder="recruiter@company.com" />
            </Field>
            <Field label="Company LinkedIn" error={errors.company_linkedin} wide>
              <input type="url" {...bind("company_linkedin")} placeholder="https://www.linkedin.com/company/…" />
            </Field>
            <Field label="Status" error={errors.status}>
              <select {...bind("status")}>
                {STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
              </select>
            </Field>
            <Field label="Date applied" error={errors.date_applied}>
              <input type="date" {...bind("date_applied")} required />
            </Field>
            <Field label="Follow up on" error={errors.follow_up_date}>
              <input type="date" {...bind("follow_up_date")} />
            </Field>

            <Field label="CV sent" error={errors.resume} wide>
              <select value={choice} onChange={(e) => setChoice(e.target.value)}>
                <option value="">No CV</option>
                {resumes.map((r) => <option key={r.id} value={r.id}>{r.label}</option>)}
                <option value="new">+ Upload a new CV…</option>
              </select>
            </Field>

            {choice === "new" && (
              <div className="upload-box span-2">
                <Field label="CV label *" error={errors.resume_label}>
                  <input value={newLabel} onChange={(e) => setNewLabel(e.target.value)}
                         required placeholder="Backend CV v2" />
                </Field>
                <Field label="File (PDF, DOC, DOCX · max 5 MB) *" error={errors.resume_file}>
                  <input type="file" accept=".pdf,.doc,.docx"
                         onChange={(e) => setNewFile(e.target.files[0] ?? null)} />
                </Field>
              </div>
            )}

            <Field label="Notes" error={errors.notes} wide>
              <textarea {...bind("notes")} placeholder="Salary range, who referred you, what you sent…" />
            </Field>
          </div>
        </div>

        <div className="dialog-actions">
          <button type="button" className="btn btn-ghost" onClick={() => ref.current.close()}>Cancel</button>
          <button className="btn btn-primary" disabled={busy}>
            {busy ? "Saving…" : editing ? "Save changes" : "Add application"}
          </button>
        </div>
      </form>
    </dialog>
  );
}