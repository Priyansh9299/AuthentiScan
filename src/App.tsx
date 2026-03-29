import { ChangeEvent, FormEvent, useEffect, useState } from "react";

type AuthMode = "login" | "signup";

type User = {
  email: string;
};

type AuthResponse = {
  token: string;
  user: User;
};

type AnalysisResult = {
  image_type: string;
  confidence: number;
  risk_score: number;
  factors: Record<string, number>;
  analysis_explanation: string[];
};

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
const TOKEN_STORAGE_KEY = "authentiscan-token";
const USER_STORAGE_KEY = "authentiscan-user";

const factorLabels: Record<string, string> = {
  ai_probability: "AI Probability",
  forgery_score: "Forgery Score",
  screenshot_probability: "Screenshot Pattern",
  metadata_tamper: "Metadata Tamper",
  noise_variance: "Noise Variance"
};

const highlightStats = [
  { value: "2-5s", label: "Average inference" },
  { value: "JWT", label: "Protected sessions" },
  { value: "5", label: "Signal categories" }
];

function App() {
  const [authMode, setAuthMode] = useState<AuthMode>("signup");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [token, setToken] = useState("");
  const [user, setUser] = useState<User | null>(null);
  const [authLoading, setAuthLoading] = useState(false);
  const [authError, setAuthError] = useState("");

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [analysisError, setAnalysisError] = useState("");
  const [analysisResult, setAnalysisResult] = useState<AnalysisResult | null>(null);

  function clearSession(nextMessage?: string) {
    setToken("");
    setUser(null);
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    window.localStorage.removeItem(USER_STORAGE_KEY);

    if (nextMessage) {
      setAuthError(nextMessage);
    }
  }

  useEffect(() => {
    const storedToken = window.localStorage.getItem(TOKEN_STORAGE_KEY);
    const storedUser = window.localStorage.getItem(USER_STORAGE_KEY);

    if (storedToken) {
      setToken(storedToken);
    }

    if (storedUser) {
      try {
        setUser(JSON.parse(storedUser) as User);
      } catch {
        window.localStorage.removeItem(USER_STORAGE_KEY);
      }
    }
  }, []);

  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl("");
      return undefined;
    }

    const nextPreviewUrl = URL.createObjectURL(selectedFile);
    setPreviewUrl(nextPreviewUrl);

    return () => {
      URL.revokeObjectURL(nextPreviewUrl);
    };
  }, [selectedFile]);

  const factors = analysisResult
    ? Object.entries(analysisResult.factors).map(([key, value]) => ({
      key,
      label: factorLabels[key] ?? key,
      value
    }))
    : [];

  async function handleAuthSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAuthLoading(true);
    setAuthError("");

    try {
      const response = await fetch(`${API_BASE_URL}/api/auth/${authMode}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ email, password })
      });

      const data = (await response.json()) as AuthResponse | { detail?: string };

      if (!response.ok) {
        throw new Error(data.detail ?? "Authentication failed.");
      }

      const authData = data as AuthResponse;

      setToken(authData.token);
      setUser(authData.user);
      window.localStorage.setItem(TOKEN_STORAGE_KEY, authData.token);
      window.localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(authData.user));
      setAuthError("");
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : "Something went wrong.");
    } finally {
      setAuthLoading(false);
    }
  }

  function handleLogout() {
    clearSession();
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);
    setAnalysisResult(null);
    setAnalysisError("");
  }

  async function handleAnalyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!selectedFile) {
      setAnalysisError("Choose an image before running the scan.");
      return;
    }

    setAnalysisLoading(true);
    setAnalysisError("");

    const formData = new FormData();
    formData.append("file", selectedFile);

    try {
      const headers: Record<string, string> = {};
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }

      const response = await fetch(`${API_BASE_URL}/api/analyze`, {
        method: "POST",
        headers,
        body: formData
      });

      const data = (await response.json()) as AnalysisResult | { detail?: string; error?: string };

      if (!response.ok) {
        const message = "error" in data ? data.error : data.detail;
        if (response.status === 401) {
          clearSession("Your session expired. Please log in again.");
          throw new Error("Your session expired. Please log in again.");
        }
        throw new Error(message ?? "Analysis failed.");
      }

      setAnalysisResult(data as AnalysisResult);
    } catch (error) {
      setAnalysisError(error instanceof Error ? error.message : "Analysis failed.");
    } finally {
      setAnalysisLoading(false);
    }
  }

  return (
    <div className="app-shell">
      <div className="ambient ambient-left" />
      <div className="ambient ambient-right" />

      <header className="hero">
        <div className="hero-copy">
          <div className="eyebrow">AI forensic detection system</div>
          <h1>Surface synthetic image signals before trust breaks down.</h1>
          <p className="hero-text">
            AuthentiScan turns your FastAPI detector into a focused forensic workstation:
            authenticate, upload, inspect, and explain image risk in one flow.
          </p>

          <div className="hero-stats">
            {highlightStats.map((stat) => (
              <div key={stat.label} className="stat-card">
                <strong>{stat.value}</strong>
                <span>{stat.label}</span>
              </div>
            ))}
          </div>
        </div>

        <section className="auth-panel">
          <div className="panel-heading">
            <span>Operator access</span>
            <h2>{user ? "Session active" : "Sign in to the lab"}</h2>
          </div>

          {user ? (
            <div className="session-card">
              <p className="session-label">Authenticated as</p>
              <p className="session-email">{user.email}</p>
              <button type="button" className="ghost-button" onClick={handleLogout}>
                Log out
              </button>
            </div>
          ) : (
            <>
              <div className="auth-toggle" role="tablist" aria-label="Authentication mode">
                <button
                  type="button"
                  className={authMode === "signup" ? "toggle-active" : ""}
                  onClick={() => setAuthMode("signup")}
                >
                  Create account
                </button>
                <button
                  type="button"
                  className={authMode === "login" ? "toggle-active" : ""}
                  onClick={() => setAuthMode("login")}
                >
                  Login
                </button>
              </div>

              <form className="auth-form" onSubmit={handleAuthSubmit}>
                <label>
                  Email
                  <input
                    type="email"
                    placeholder="investigator@lab.io"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    required
                  />
                </label>

                <label>
                  Password
                  <input
                    type="password"
                    placeholder="At least something memorable"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    required
                  />
                </label>

                {authError ? <p className="error-banner">{authError}</p> : null}

                <button type="submit" className="primary-button" disabled={authLoading}>
                  {authLoading
                    ? "Authenticating..."
                    : authMode === "signup"
                      ? "Create account"
                      : "Login"}
                </button>
              </form>
            </>
          )}
        </section>
      </header>

      <main className="workspace">
        <section className="upload-card">
          <div className="section-copy">
            <span className="section-kicker">Step 1</span>
            <h2>Submit an image for forensic analysis</h2>
            <p>
              PNG, JPG, WEBP, or BMP are supported. Tokens are optional for the backend,
              but signing in keeps the flow aligned with your auth endpoints.
            </p>
          </div>

          <form className="upload-form" onSubmit={handleAnalyze}>
            <label className="dropzone">
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp,image/bmp"
                onChange={handleFileChange}
              />
              <span className="dropzone-tag">Upload evidence</span>
              <strong>{selectedFile ? selectedFile.name : "Drop an image or click to browse"}</strong>
              <small>
                {selectedFile
                  ? `${Math.round(selectedFile.size / 1024)} KB selected`
                  : "Maximum recommended size: 10 MB"}
              </small>
            </label>

            <button type="submit" className="primary-button" disabled={analysisLoading}>
              {analysisLoading ? "Running forensic scan..." : "Analyze image"}
            </button>

            {analysisError ? <p className="error-banner">{analysisError}</p> : null}
          </form>
        </section>

        <section className="preview-card">
          <div className="section-copy">
            <span className="section-kicker">Step 2</span>
            <h2>Inspect the sample</h2>
          </div>

          {previewUrl ? (
            <div className="preview-frame">
              <img src={previewUrl} alt="Selected upload preview" />
            </div>
          ) : (
            <div className="preview-empty">
              <p>No image loaded yet.</p>
              <span>The selected file preview will appear here before analysis.</span>
            </div>
          )}
        </section>
      </main>

      <section className="results-card">
        <div className="section-copy">
          <span className="section-kicker">Step 3</span>
          <h2>Read the forensic verdict</h2>
          <p>
            Confidence, risk score, and signal breakdown all come straight from the backend
            response so the UI stays faithful to your API contract.
          </p>
        </div>

        {analysisResult ? (
          <div className="results-grid">
            <div className="verdict-panel">
              <div className="verdict-chip">{analysisResult.image_type}</div>
              <div className="meter">
                <div className="meter-ring">
                  <span>{analysisResult.confidence}%</span>
                </div>
                <div className="meter-copy">
                  <p>Model confidence</p>
                  <strong>{analysisResult.risk_score}% risk score</strong>
                </div>
              </div>

              <div className="explanations">
                {analysisResult.analysis_explanation.map((item) => (
                  <p key={item}>{item}</p>
                ))}
              </div>
            </div>

            <div className="factor-panel">
              <h3>Signal breakdown</h3>
              <div className="factor-list">
                {factors.map((factor) => (
                  <div key={factor.key} className="factor-row">
                    <div className="factor-header">
                      <span>{factor.label}</span>
                      <strong>{factor.value}%</strong>
                    </div>
                    <div className="factor-bar">
                      <div style={{ width: `${factor.value}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="results-empty">
            <p>Results will appear here once the backend returns an analysis payload.</p>
            <span>Run a scan to populate confidence, risk, and explanation cards.</span>
          </div>
        )}
      </section>
    </div>
  );
}

export default App;
