const { useEffect, useState } = React;

const STORAGE_KEY = "openai-appliance-admin-token";

async function apiRequest(path, options = {}, token) {
  const headers = options.headers ? { ...options.headers } : {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  const response = await fetch(path, {
    ...options,
    headers,
  });
  if (!response.ok) {
    let message = "";
    try {
      const data = await response.json();
      message = data.detail || JSON.stringify(data);
    } catch (error) {
      message = await response.text();
    }
    const error = new Error(message || `Request failed with status ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function LoginForm({ onSuccess, loading, error }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  const handleSubmit = async (event) => {
    event.preventDefault();
    onSuccess(username.trim(), password);
  };

  return (
    <div className="card">
      <h2>Administrator Login</h2>
      <form onSubmit={handleSubmit}>
        <label>
          Username
          <input
            type="text"
            autoComplete="username"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            required
            disabled={loading}
          />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            required
            disabled={loading}
          />
        </label>
        <div>
          <button type="submit" disabled={loading}>
            {loading ? "Signing in..." : "Sign in"}
          </button>
        </div>
        {error ? <div className="error">{error}</div> : null}
      </form>
    </div>
  );
}

function ModelsTable({ models, onLoad, onUnload, loading }) {
  if (!models.length) {
    return <p>No models configured.</p>;
  }

  return (
    <table>
      <thead>
        <tr>
          <th>Model ID</th>
          <th>Path</th>
          <th>Threads</th>
          <th>Max Tokens</th>
          <th>Status</th>
          <th>Actions</th>
        </tr>
      </thead>
      <tbody>
        {models.map((model) => (
          <tr key={model.id}>
            <td>{model.id}{model.is_default ? " (default)" : ""}</td>
            <td>{model.path}</td>
            <td>{model.num_threads}</td>
            <td>{model.max_tokens}</td>
            <td>
              <span className={`status-pill ${model.is_loaded ? "status-loaded" : "status-unloaded"}`}>
                {model.is_loaded ? "Loaded" : "Not loaded"}
              </span>
            </td>
            <td>
              <button
                onClick={() => onLoad(model.id)}
                disabled={loading || model.is_loaded}
              >
                Load
              </button>
              <button
                className="secondary"
                onClick={() => onUnload(model.id)}
                disabled={loading || !model.is_loaded}
                style={{ marginLeft: "0.5rem" }}
              >
                Unload
              </button>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Dashboard({ token, onLogout }) {
  const [models, setModels] = useState([]);
  const [logText, setLogText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [otaStatus, setOtaStatus] = useState(null);
  const [otaMessage, setOtaMessage] = useState("");
  const [otaLoading, setOtaLoading] = useState(false);

  const refreshData = async () => {
    try {
      setError("");
      const [modelsResponse, logResponse] = await Promise.all([
        apiRequest("/admin/api/models", { method: "GET" }, token),
        apiRequest("/admin/api/logs", { method: "GET" }, token),
      ]);
      setModels(modelsResponse.models);
      setLogText(logResponse.log);
      await refreshOTAStatus();
    } catch (err) {
      setError(err.message || "Failed to refresh data");
      if (err.status === 401) {
        onLogout();
      }
    }
  };

  const refreshOTAStatus = async () => {
    try {
      const response = await apiRequest("/admin/api/ota/status", { method: "GET" }, token);
      setOtaStatus(response.status);
    } catch (err) {
      setOtaStatus({
        enabled: false,
        current_version: null,
        available_version: null,
        last_checked_at: null,
        release_notes: null,
        downloaded: false,
        image: null,
        status: err.message || "OTA status unavailable",
      });
      if (err.status === 401) {
        onLogout();
      }
    }
  };

  useEffect(() => {
    refreshData();
  }, []);

  const performAction = async (modelId, action) => {
    try {
      setLoading(true);
      setError("");
      const response = await apiRequest(
        `/admin/api/models/${modelId}/${action}`,
        { method: "POST" },
        token
      );
      setModels(response.models);
    } catch (err) {
      setError(err.message || `Failed to ${action} model`);
      if (err.status === 401) {
        onLogout();
      }
    } finally {
      setLoading(false);
    }
  };

  const handleOTACheck = async () => {
    if (!otaStatus || !otaStatus.enabled) {
      return;
    }
    try {
      setOtaLoading(true);
      setOtaMessage("");
      const response = await apiRequest(
        "/admin/api/ota/check",
        { method: "POST" },
        token
      );
      setOtaStatus(response.status);
      setOtaMessage(response.message);
    } catch (err) {
      setOtaMessage(err.message || "Failed to check for updates");
      if (err.status === 401) {
        onLogout();
      }
    } finally {
      setOtaLoading(false);
    }
  };

  const handleOTAApply = async () => {
    if (!otaStatus || !otaStatus.enabled) {
      return;
    }
    try {
      setOtaLoading(true);
      setOtaMessage("");
      const response = await apiRequest(
        "/admin/api/ota/apply",
        { method: "POST" },
        token
      );
      setOtaStatus(response.status);
      setOtaMessage(response.message);
    } catch (err) {
      setOtaMessage(err.message || "Failed to apply update");
      if (err.status === 401) {
        onLogout();
      }
    } finally {
      setOtaLoading(false);
    }
  };

  return (
    <>
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <h2>Models</h2>
          <div>
            <button onClick={refreshData} disabled={loading}>Refresh</button>
            <button className="secondary" onClick={onLogout} style={{ marginLeft: "0.5rem" }}>
              Sign out
            </button>
          </div>
        </div>
        {error ? <div className="error">{error}</div> : null}
        <ModelsTable
          models={models}
          onLoad={(id) => performAction(id, "load")}
          onUnload={(id) => performAction(id, "unload")}
          loading={loading}
        />
      </div>
      {otaStatus ? (
        <div className="card">
          <h2>Software Updates</h2>
          <p>
            <strong>Current version:</strong> {otaStatus.current_version || "unknown"}
          </p>
          <p>
            <strong>Status:</strong> {otaStatus.status}
          </p>
          {otaStatus.last_checked_at ? (
            <p className="muted">Last checked: {new Date(otaStatus.last_checked_at).toLocaleString()}</p>
          ) : null}
          {otaStatus.available_version ? (
            <p>
              <strong>Available version:</strong> {otaStatus.available_version}
            </p>
          ) : null}
          {otaStatus.release_notes ? (
            <details style={{ marginBottom: "1rem" }}>
              <summary>Release notes</summary>
              <pre className="release-notes">{otaStatus.release_notes}</pre>
            </details>
          ) : null}
          <div>
            <button onClick={handleOTACheck} disabled={otaLoading || !otaStatus.enabled}>
              {otaLoading ? "Checking..." : "Check for updates"}
            </button>
            <button
              className="secondary"
              onClick={handleOTAApply}
              disabled={
                otaLoading ||
                !otaStatus.enabled ||
                !otaStatus.available_version ||
                !otaStatus.downloaded
              }
              style={{ marginLeft: "0.5rem" }}
            >
              Apply update
            </button>
          </div>
          {otaMessage ? <div className="info">{otaMessage}</div> : null}
        </div>
      ) : null}
      <div className="card">
        <h2>Recent Logs</h2>
        <textarea value={logText} readOnly />
      </div>
    </>
  );
}

function App() {
  const [token, setToken] = useState(() => localStorage.getItem(STORAGE_KEY) || "");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleLogin = async (username, password) => {
    try {
      setLoading(true);
      setError("");
      const response = await apiRequest(
        "/admin/api/login",
        {
          method: "POST",
          body: JSON.stringify({ username, password }),
        }
      );
      localStorage.setItem(STORAGE_KEY, response.token);
      setToken(response.token);
    } catch (err) {
      setError(err.message || "Invalid credentials");
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem(STORAGE_KEY);
    setToken("");
  };

  return token ? (
    <Dashboard token={token} onLogout={handleLogout} />
  ) : (
    <LoginForm onSuccess={handleLogin} loading={loading} error={error} />
  );
}

const rootElement = document.getElementById("root");
ReactDOM.createRoot(rootElement).render(<App />);
