import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";

const crops = ["Tomato", "Potato", "Maize"];

function BrandMark() {
  return (
    <div className="brand-mark" aria-hidden="true">
      <svg viewBox="0 0 48 48" fill="none">
        <path d="M39 8C21 8 10 16 10 29c0 6 4 10 10 10C34 39 39 24 39 8Z" fill="currentColor" />
        <path d="M7 41c6-11 14-17 25-21" stroke="#17372a" strokeWidth="3" strokeLinecap="round" />
      </svg>
    </div>
  );
}

function LockIcon() {
  return (
    <svg className="inline-icon" viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <rect x="4" y="8" width="12" height="9" rx="2" stroke="currentColor" strokeWidth="1.5" />
      <path d="M6.5 8V6a3.5 3.5 0 0 1 7 0v2" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  );
}

function CropChips() {
  return (
    <div className="crop-list" aria-label="Crops in focus">
      {crops.map((crop) => (
        <span className="crop-chip" key={crop}>
          <svg className="crop-chip-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path d="M19.5 4.5C12 4.5 6 7.7 6 13.2c0 3 1.9 4.8 4.7 4.8 5.2 0 8.8-5.3 8.8-13.5Z" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" />
            <path d="M3.5 21c3-5.1 6.6-8.4 11.3-10.8" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
          </svg>{crop}
        </span>
      ))}
    </div>
  );
}

function AuthForm({ mode, onModeChange, onAuthenticated }) {
  const isSignup = mode === "signup";
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      const user = isSignup
        ? await api.signup({ username, email, password })
        : await api.login({ username, password });
      onAuthenticated(user);
    } catch (err) {
      setError(err.message || "Could not sign in. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="auth-card" aria-labelledby="auth-title">
      <div className="card-eyebrow"><span className="eyebrow-dot" />GROW WITH CONFIDENCE</div>
      <h2 id="auth-title">{isSignup ? "Create your account" : "Welcome back"}</h2>
      <p className="card-intro">
        {isSignup ? "Join your growing community with a secure account." : "Sign in to continue to your agriculture workspace."}
      </p>

      <div className="mode-tabs" role="tablist" aria-label="Account access">
        <button type="button" role="tab" aria-selected={!isSignup} className={!isSignup ? "mode-tab active" : "mode-tab"} onClick={() => onModeChange("login")}>Sign in</button>
        <button type="button" role="tab" aria-selected={isSignup} className={isSignup ? "mode-tab active" : "mode-tab"} onClick={() => onModeChange("signup")}>Create account</button>
      </div>

      <form onSubmit={handleSubmit} className="auth-form">
        <label htmlFor="username">Username</label>
        <input id="username" name="username" autoComplete="username" minLength={3} maxLength={32} pattern="[A-Za-z0-9_]+" required value={username} onChange={(event) => setUsername(event.target.value)} placeholder="e.g. greenfield23" />
        {isSignup && <>
          <label htmlFor="email">Email address</label>
          <input id="email" name="email" type="email" autoComplete="email" maxLength={254} required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" />
        </>}
        <label htmlFor="password">Password</label>
        <input id="password" name="password" type="password" autoComplete={isSignup ? "new-password" : "current-password"} minLength={isSignup ? 10 : 1} maxLength={128} required value={password} onChange={(event) => setPassword(event.target.value)} placeholder={isSignup ? "At least 10 characters" : "Your password"} />
        {error && <div className="form-error" role="alert">{error}</div>}
        <button className="primary-button" type="submit" disabled={busy}>
          {busy ? "Please wait…" : isSignup ? "Create account" : "Sign in"}
          {!busy && <span aria-hidden="true">→</span>}
        </button>
      </form>
      <p className="secure-note"><LockIcon /> Your account is protected with secure sign-in</p>
    </section>
  );
}

function UploadPanel({ onComplete }) {
  const inputRef = useRef(null);
  const [crop, setCrop] = useState("Tomato");
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [progress, setProgress] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [dragging, setDragging] = useState(false);

  useEffect(() => {
    if (!file) {
      setPreviewUrl("");
      return undefined;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function acceptFile(candidate) {
    setError("");
    setSuccess("");
    setProgress(0);
    if (!candidate) return;
    const extension = candidate.name.split(".").pop()?.toLowerCase();
    if (!(["jpg", "jpeg", "png", "webp"].includes(extension))) {
      setFile(null);
      setError("Choose a JPG, PNG, or WebP image.");
      return;
    }
    if (candidate.size > 5 * 1024 * 1024) {
      setFile(null);
      setError("This image is larger than 5 MB. Choose a smaller file.");
      return;
    }
    if (candidate.type && !["image/jpeg", "image/png", "image/webp"].includes(candidate.type)) {
      setFile(null);
      setError("The selected file type is not supported. Choose a JPG, PNG, or WebP image.");
      return;
    }
    setFile(candidate);
  }

  function onDrop(event) {
    event.preventDefault();
    setDragging(false);
    acceptFile(event.dataTransfer.files?.[0]);
  }

  async function handleUpload() {
    if (!file) return;
    setBusy(true);
    setError("");
    setSuccess("");
    setProgress(0);
    const formData = new FormData();
    formData.append("crop", crop);
    formData.append("file", file);
    try {
      const scan = await api.uploadScan(formData, setProgress);
      setSuccess(`${scan.original_filename} was uploaded and analyzed.`);
      onComplete(scan);
    } catch (err) {
      setError(err.message || "Upload failed. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="upload-panel" aria-labelledby="upload-title">
      <div className="upload-heading-row">
        <div>
          <p className="upload-kicker">CROP HEALTH CHECK</p>
          <h3 id="upload-title">Start with a leaf photo</h3>
        </div>
        <span className="upload-limit">JPG · PNG · WEBP<br />UP TO 5 MB</span>
      </div>
      <p className="upload-description">Choose the crop, then add a clear photo of the affected leaf.</p>

      <div className="crop-picker" role="group" aria-label="Choose a crop">
        {crops.map((item) => (
          <button key={item} type="button" className={crop === item ? "crop-option selected" : "crop-option"} aria-pressed={crop === item} onClick={() => setCrop(item)} disabled={busy}>
            {item}
          </button>
        ))}
      </div>

      <input
        ref={inputRef}
        className="visually-hidden"
        type="file"
        accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
        aria-label="Select a leaf image"
        onChange={(event) => acceptFile(event.target.files?.[0])}
      />

      {file ? (
        <div className="selected-image-card">
          {previewUrl && <img className="image-preview" src={previewUrl} alt={`Preview of ${file.name}`} />}
          <div className="selected-image-meta">
            <strong>{file.name}</strong>
            <span>{(file.size / (1024 * 1024)).toFixed(2)} MB · {crop}</span>
          </div>
          <button className="text-button" type="button" onClick={() => { setFile(null); setSuccess(""); if (inputRef.current) inputRef.current.value = ""; }} disabled={busy}>Remove</button>
        </div>
      ) : (
        <button
          type="button"
          className={dragging ? "dropzone is-dragging" : "dropzone"}
          onClick={() => inputRef.current?.click()}
          onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); inputRef.current?.click(); } }}
          onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          disabled={busy}
        >
          <span className="upload-icon" aria-hidden="true">↑</span>
          <strong>Drop your leaf photo here</strong>
          <span>or <span className="browse-link">browse files</span> from your device</span>
        </button>
      )}

      {busy && (
        <div className="progress-wrap" aria-live="polite">
          <div className="progress-label"><span>Uploading securely</span><span>{progress}%</span></div>
          <progress value={progress} max="100" aria-label={`Upload progress ${progress}%`} />
        </div>
      )}
      {error && <p className="upload-message error-message" role="alert">{error}</p>}
      {success && <p className="upload-message success-message" role="status">{success}</p>}

      <button className="primary-button upload-button" type="button" onClick={handleUpload} disabled={!file || busy}>
        {busy ? "Uploading…" : "Upload image"}<span aria-hidden="true">→</span>
      </button>
      <p className="privacy-hint"><LockIcon /> Your images stay private to your account.</p>
    </section>
  );
}

function prettyLabel(label = "") {
  return label.split("___").pop().replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function ResultPanel({ scan, onBack, onRetry }) {
  const [retrying, setRetrying] = useState(false);
  const [error, setError] = useState("");
  const [speaking, setSpeaking] = useState(false);
  const analyzed = scan.status === "analyzed";

  useEffect(() => () => window.speechSynthesis?.cancel(), []);

  function toggleSpeech() {
    if (!("speechSynthesis" in window) || !("SpeechSynthesisUtterance" in window)) {
      setError("Voice read-out is not available in this browser.");
      return;
    }
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }
    const advice = [scan.recommendation, ...(scan.recommendation_actions || [])].filter(Boolean).join(". ");
    if (!advice) return;
    const utterance = new SpeechSynthesisUtterance(advice);
    utterance.lang = "en-US";
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => { setSpeaking(false); setError("Could not read the advice aloud. Try again."); };
    setError("");
    setSpeaking(true);
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  }

  function savePdf() {
    if (!analyzed) return;
    window.print();
  }

  async function retry() {
    setRetrying(true);
    setError("");
    try {
      onRetry(await api.analyzeScan(scan.id));
    } catch (err) {
      setError(err.message || "Could not analyze this image.");
    } finally {
      setRetrying(false);
    }
  }

  return (
    <section className="auth-card result-card" aria-labelledby="result-title">
      <button className="back-button" onClick={onBack}>← Back to new check</button>
      <div className="result-title-row">
        <div>
          <p className="upload-kicker">CROP HEALTH CHECK</p>
          <h2 id="result-title">{analyzed ? prettyLabel(scan.predicted_label) : "Analysis unavailable"}</h2>
        </div>
        <div className="result-badges">
          {scan.prediction_mode === "model" && scan.is_confident === false && <span className="mode-badge uncertain-badge">LOW CONFIDENCE</span>}
          <span className={scan.prediction_mode === "demo" ? "mode-badge demo-badge" : "mode-badge model-badge"}>
            {scan.prediction_mode === "demo" ? "DEMO ESTIMATE" : "MODEL RESULT"}
          </span>
        </div>
      </div>
      <p className="card-intro">{scan.crop} · {scan.original_filename}</p>

      {analyzed && <div className="result-actions" aria-label="Result tools">
        <button className="result-action" type="button" onClick={toggleSpeech}>{speaking ? "Stop read-out" : "Read advice aloud"}</button>
        <button className="result-action" type="button" onClick={savePdf}>Save report as PDF</button>
      </div>}

      <div className="result-image-wrap">
        <img src={api.scanImageUrl(scan.id)} alt={`Uploaded ${scan.crop.toLowerCase()} leaf`} />
      </div>

      {analyzed ? (
        <>
          <div className="confidence-panel">
            <div className="confidence-label"><span>{scan.prediction_mode === "demo" ? "Illustrative demo score" : "Model confidence"}</span><strong>{Math.round((scan.confidence || 0) * 100)}%</strong></div>
            <div className="confidence-track"><span style={{ width: `${Math.round((scan.confidence || 0) * 100)}%` }} /></div>
            {scan.prediction_mode === "model" && scan.is_confident === false && <p className="uncertain-note" role="status">This result is below the model’s review threshold. Treat it as uncertain.</p>}
          </div>
          <div className="recommendation-block">
            <h3>What to do next</h3>
            <p>{scan.recommendation}</p>
            <ul>{(scan.recommendation_actions || []).map((action, index) => <li key={`${index}-${action}`}>{action}</li>)}</ul>
          </div>
          <p className={scan.prediction_mode === "demo" ? "disclaimer demo-disclaimer" : "disclaimer"} role="note">{scan.explanation}</p>
        </>
      ) : (
        <div className="analysis-error-box">
          <strong>We saved your image, but could not finish the analysis.</strong>
          <p>{scan.explanation || "Check that the model setup is complete, then try again."}</p>
          <button className="secondary-button" type="button" onClick={retry} disabled={retrying}>{retrying ? "Analyzing…" : "Try analysis again"}</button>
        </div>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
    </section>
  );
}

function HistoryPanel({ onSelect }) {
  const [scans, setScans] = useState([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState("");
  const [deletingId, setDeletingId] = useState(null);
  const [toast, setToast] = useState("");
  const toastTimer = useRef(null);
  const pageSize = 12;

  useEffect(() => () => { window.clearTimeout(toastTimer.current); }, []);

  async function loadPage(nextOffset, append = false) {
    setError("");
    try {
      const page = await api.listScans({ limit: pageSize, offset: nextOffset });
      setScans((current) => append ? [...current, ...page.scans] : page.scans);
      setTotal(page.total);
      setOffset(nextOffset + page.scans.length);
    } catch (err) {
      setError(err.message || "Could not load your scan history.");
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  }

  useEffect(() => { loadPage(0); }, []);

  async function removeScan(event, scan) {
    event.stopPropagation();
    if (!window.confirm(`Delete this ${scan.crop} scan and its stored image?`)) return;
    setDeletingId(scan.id);
    try {
      await api.deleteScan(scan.id);
      setScans((current) => current.filter((item) => item.id !== scan.id));
      setTotal((current) => Math.max(0, current - 1));
      setOffset((current) => Math.max(0, current - 1));
      setToast("Scan and stored image deleted.");
      window.clearTimeout(toastTimer.current);
      toastTimer.current = window.setTimeout(() => setToast(""), 3200);
    } catch (err) {
      setError(err.message || "Could not delete this scan.");
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <section className="auth-card history-card" aria-labelledby="history-title">
      <div className="card-eyebrow"><span className="eyebrow-dot" />YOUR RECORDS</div>
      <div className="history-heading"><div><h2 id="history-title">Scan history</h2><p className="card-intro">Your uploaded leaf photos and their results.</p></div><span className="history-count">{total} {total === 1 ? "scan" : "scans"}</span></div>
      {loading ? <div className="history-loading" aria-live="polite">Loading your scans…</div> : scans.length === 0 ? (
        <div className="empty-history"><span aria-hidden="true"><svg viewBox="0 0 24 24" fill="none"><path d="M19 4c-7.6 0-13 3.3-13 9.1 0 3.1 2 4.9 4.9 4.9C16.5 18 19 11.8 19 4Z" stroke="currentColor" strokeWidth="1.7" /><path d="M4 21c3.1-5.1 6.6-8.3 11.2-10.5" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" /></svg></span><strong>No scans yet</strong><p>Your uploaded photos and results will appear here.</p></div>
      ) : (
        <div className="history-list">
          {scans.map((scan) => (
            <article className="history-item" key={scan.id}>
              <button className="history-open" type="button" onClick={() => onSelect(scan)} aria-label={`Open ${scan.crop} scan result`}>
                <img src={api.scanImageUrl(scan.id)} alt="" />
                <span className="history-item-copy"><strong>{scan.status === "analyzed" ? prettyLabel(scan.predicted_label) : scan.crop}</strong><span>{scan.crop} · {new Date(scan.created_at).toLocaleDateString()}</span></span>
                <span className={scan.status === "analyzed" ? "history-status" : "history-status pending-status"}>{scan.status === "analyzed" ? `${Math.round((scan.confidence || 0) * 100)}%` : scan.status.replaceAll("_", " ")}</span>
              </button>
              <button className="delete-scan" type="button" onClick={(event) => removeScan(event, scan)} disabled={deletingId === scan.id} aria-label={`Delete ${scan.crop} scan`} title="Delete scan">{deletingId === scan.id ? "…" : "×"}</button>
            </article>
          ))}
        </div>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
      {toast && <p className="success-toast" role="status">{toast}</p>}
      {scans.length < total && <button className="load-more-button" type="button" onClick={() => { setLoadingMore(true); loadPage(offset, true); }} disabled={loadingMore}>{loadingMore ? "Loading…" : "Load more scans"}</button>}
    </section>
  );
}

function Workspace({ user, onLogout }) {
  const [view, setView] = useState("upload");
  const [selectedScan, setSelectedScan] = useState(null);

  function handleScan(scan) {
    setSelectedScan(scan);
    setView("result");
  }

  return (
    <section className="auth-card signed-in-card">
      <div className="workspace-topline">
        <div className="card-eyebrow"><span className="eyebrow-dot" />YOUR WORKSPACE</div>
        <button className="signout-button" onClick={onLogout}>Sign out</button>
      </div>
      <h2 className="workspace-greeting">Good to have you here, {user.username}.</h2>
      <nav className="workspace-nav" aria-label="Your workspace">
        <button type="button" className={view === "upload" || view === "result" ? "workspace-tab active" : "workspace-tab"} onClick={() => setView("upload")}>New check</button>
        <button type="button" className={view === "history" ? "workspace-tab active" : "workspace-tab"} onClick={() => setView("history")}>Scan history</button>
      </nav>
      {view === "upload" && <>
        <p className="card-intro">Upload a leaf photo to prepare a crop-health check for your farm.</p>
        <UploadPanel onComplete={handleScan} />
      </>}
      {view === "result" && selectedScan && <ResultPanel scan={selectedScan} onBack={() => setView("upload")} onRetry={setSelectedScan} />}
      {view === "history" && <HistoryPanel onSelect={(scan) => { setSelectedScan(scan); setView("result"); }} />}
    </section>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [mode, setMode] = useState("login");
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState("");

  useEffect(() => {
    let active = true;
    api.currentUser()
      .then((currentUser) => { if (active) setUser(currentUser); })
      .catch((err) => {
        if (active && err.status !== 401) setPageError("Could not connect to the app server. Is it running?");
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function handleLogout() {
    setPageError("");
    try {
      await api.logout();
      setUser(null);
      setMode("login");
    } catch (err) {
      setPageError(err.message || "Could not sign out.");
    }
  }

  return (
    <main className="page-shell">
      <section className="visual-panel" aria-label="Project introduction">
        <div className="visual-topline"><BrandMark /><span>SMART AGRICULTURE</span></div>
        <div className="visual-copy">
          <p className="visual-kicker">A HEALTHIER HARVEST STARTS HERE</p>
          <h1>Smart Agriculture Assistant</h1>
          <p className="tagline">See the signs. Support every season.</p>
          <p className="visual-description">Practical crop-health insights to help growers make more informed decisions, one leaf at a time.</p>
          <div className="crop-label">CROPS IN FOCUS</div>
          <CropChips />
        </div>
        <div className="visual-footer"><div className="footer-rule" /><span>GROWER TOOLS · CROP CARE · CLEARER CHOICES</span></div>
        <div className="leaf-orbit orbit-one" aria-hidden="true" />
        <div className="leaf-orbit orbit-two" aria-hidden="true" />
      </section>

      <section className="form-panel" aria-label="Account access">
        <div className="form-panel-top"><span className="online-indicator" />LOCAL DEMO</div>
        {loading ? (
          <section className="auth-card loading-card" aria-live="polite" aria-label="Loading account">
            <div className="skeleton skeleton-short" /><div className="skeleton skeleton-title" />
            <div className="skeleton skeleton-line" /><div className="skeleton skeleton-input" /><div className="skeleton skeleton-input" />
          </section>
        ) : user ? (
          <Workspace user={user} onLogout={handleLogout} />
        ) : (
          <AuthForm mode={mode} onModeChange={(nextMode) => { setPageError(""); setMode(nextMode); }} onAuthenticated={setUser} />
        )}
        {pageError && <p className="page-error" role="alert">{pageError}</p>}
        <p className="panel-footnote">Built for growers, students, and tomorrow’s farms.</p>
      </section>
    </main>
  );
}
