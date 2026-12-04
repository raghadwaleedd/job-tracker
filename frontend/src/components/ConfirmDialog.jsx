import { useEffect, useRef } from "react";

export default function ConfirmDialog({ title, message, confirmLabel = "Delete", onConfirm, onCancel }) {
  const ref = useRef(null);

  useEffect(() => {
    const el = ref.current;
    if (el && !el.open) el.showModal();
  }, []);

  return (
    <dialog ref={ref} className="dialog-sm" onClose={onCancel}>
      <div className="dialog-body">
        <h2>{title}</h2>
        <p className="muted">{message}</p>
      </div>
      <div className="dialog-actions">
        <button className="btn btn-ghost" onClick={() => ref.current.close()}>Cancel</button>
        <button className="btn btn-danger" onClick={onConfirm}>{confirmLabel}</button>
      </div>
    </dialog>
  );
}