import { useState, useEffect } from "react";
import { importOpsCsv } from "../api/client";
import { useToast } from "./shared/Toast";

export default function CsvImportModal({ onClose, onDone }) {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const { showSuccess, showError } = useToast();

  // Close on Escape key
  useEffect(() => {
    const handleKeyDown = (e) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  const handleUpload = async () => {
    if (!file) return;
    setLoading(true);
    setError(null);
    try {
      const res = await importOpsCsv(file);
      setResult(res);
      showSuccess(`Imported ${res.rosters} rosters, ${res.trips} trips`);
    } catch (err) {
      const msg = err.response?.data?.detail || err.message;
      setError(msg);
      showError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose} role="dialog" aria-modal="true" aria-label="Import Ops Plan CSV">
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>Import Ops Plan CSV</h3>
          <button className="modal-close" onClick={onClose} aria-label="Close dialog">&times;</button>
        </div>

        {!result ? (
          <div className="modal-body">
            <p style={{ marginBottom: 12, color: "var(--color-text-muted)", fontSize: 13 }}>
              Upload your Ops Plan CSV file. This will create buses, drivers, rosters, and trips.
            </p>
            <div className="csv-upload-area">
              <input
                type="file"
                accept=".csv"
                onChange={(e) => setFile(e.target.files[0])}
              />
              {file && <p className="csv-file-name">{file.name} ({(file.size / 1024).toFixed(1)} KB)</p>}
            </div>
            {error && <div className="error" style={{ marginTop: 12 }}>{error}</div>}
            <div className="modal-actions">
              <button className="btn-secondary" onClick={onClose}>Cancel</button>
              <button className="btn-primary" onClick={handleUpload} disabled={!file || loading}>
                {loading ? "Importing..." : "Import"}
              </button>
            </div>
          </div>
        ) : (
          <div className="modal-body">
            <div className="import-result">
              <div className="import-result-icon">&#10003;</div>
              <h4>Import Complete</h4>
              <div className="import-stats">
                <div className="import-stat"><span>{result.buses}</span> Buses</div>
                <div className="import-stat"><span>{result.drivers}</span> Drivers</div>
                <div className="import-stat"><span>{result.rosters}</span> Rosters</div>
                <div className="import-stat"><span>{result.trips}</span> Trips</div>
              </div>
            </div>
            <div className="modal-actions">
              <button className="btn-primary" onClick={onDone}>Done</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
