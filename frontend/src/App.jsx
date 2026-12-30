import { useEffect, useRef, useState } from "react";
import "./App.css";

const API_BASE = "https://anpr-toll-system.onrender.com";

export default function App() {
  const [activeTab, setActiveTab] = useState("overview");
  const [vehicles, setVehicles] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [online, setOnline] = useState(true);
  const [autoRefresh, setAutoRefresh] = useState(false);

  const [plate, setPlate] = useState("");
  const [owner, setOwner] = useState("");
  const [balance, setBalance] = useState("500");
  const [scanPlate, setScanPlate] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");

  const [message, setMessage] = useState("");
  const [scanning, setScanning] = useState(false);
  const [previewUrl, setPreviewUrl] = useState("");
  const fileInputRef = useRef(null);

  const fetchData = async () => {
    try {
      const [vRes, tRes] = await Promise.all([
        fetch(`${API_BASE}/vehicles`),
        fetch(`${API_BASE}/transactions`),
      ]);
      if (!vRes.ok || !tRes.ok) throw new Error("API error");
      setVehicles(await vRes.json());
      setTransactions(await tRes.json());
      setOnline(true);
    } catch {
      setOnline(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  useEffect(() => {
    if (!autoRefresh) return;
    const id = setInterval(fetchData, 3000);
    return () => clearInterval(id);
  }, [autoRefresh]);

  const handleRegister = async (e) => {
    e.preventDefault();
    if (!plate.trim() || !owner.trim()) return;
    const res = await fetch(`${API_BASE}/vehicles/register`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        plate_number: plate.trim().toUpperCase(),
        owner_name: owner.trim(),
        initial_balance: Number(balance) || 0,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      setMessage(`Error: ${data.detail}`);
    } else {
      setMessage(`Registered ${data.plate_number} with ₹${data.wallet_balance.toFixed(2)}`);
      setPlate("");
      setOwner("");
      fetchData();
    }
  };

  const handleTopUp = async (plateNumber, amount = 200) => {
    const res = await fetch(`${API_BASE}/vehicles/${plateNumber}/topup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ amount }),
    });
    const data = await res.json();
    if (res.ok) {
      setMessage(`Topped up ${plateNumber} → New Balance: ₹${data.new_balance.toFixed(2)}`);
      fetchData();
    }
  };

  const handleScan = async (e) => {
    e.preventDefault();
    if (!scanPlate.trim()) return;
    const res = await fetch(`${API_BASE}/toll/scan`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ plate_number: scanPlate.trim().toUpperCase() }),
    });
    const data = await res.json();
    if (!res.ok) {
      setMessage(`Error: ${data.detail}`);
    } else {
      setMessage(
        `${data.plate_number} → ${data.status} (Balance: ₹${Number(data.wallet_balance || 0).toFixed(2)})`
      );
      setScanPlate("");
      fetchData();
    }
  };

  const processImageFile = async (file) => {
    if (!file) return;
    setPreviewUrl(URL.createObjectURL(file));
    setScanning(true);
    setMessage("Scanning image with EasyOCR...");

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(`${API_BASE}/toll/scan-image`, {
        method: "POST",
        body: formData,
      });
      const data = await res.json();
      if (!res.ok) {
        setMessage(`Error: ${data.detail}`);
      } else {
        setMessage(
          `OCR Result: ${data.plate_number} → ${data.status} (Balance: ₹${Number(
            data.wallet_balance || 0
          ).toFixed(2)})`
        );
        fetchData();
      }
    } catch {
      setMessage("Error: Failed to upload image to backend.");
    } finally {
      setScanning(false);
    }
  };

  // KPI metrics
  const totalRevenue = transactions
    .filter((t) => t.status === "CHARGED")
    .reduce((sum, t) => sum + Number(t.amount || 0), 0);
  const chargedCount = transactions.filter((t) => t.status === "CHARGED").length;
  const cooldownCount = transactions.filter((t) => t.status === "SKIPPED_COOLDOWN").length;
  const insufficientCount = transactions.filter((t) => t.status === "INSUFFICIENT_BALANCE").length;
  const unregisteredCount = transactions.filter((t) => t.status === "UNREGISTERED").length;
  const totalTx = transactions.length || 1;

  // Filtered data
  const q = search.trim().toUpperCase();
  const filteredVehicles = vehicles.filter(
    (v) => v.plate_number.includes(q) || v.owner_name.toUpperCase().includes(q)
  );
  const filteredTransactions = transactions.filter((t) => {
    const matchPlate = t.plate_number.includes(q);
    const matchStatus = statusFilter === "ALL" || t.status === statusFilter;
    return matchPlate && matchStatus;
  });

  const renderScannerCard = () => (
    <section className="card">
      <div className="card-header">
        <h2>Live Scanner &amp; Toll Charge (₹100)</h2>
      </div>
      <form className="row" onSubmit={handleScan}>
        <input
          className="input"
          placeholder="Manual plate (e.g. MH20DV2366)"
          value={scanPlate}
          onChange={(e) => setScanPlate(e.target.value)}
        />
        <button className="btn" type="submit">
          Charge Toll
        </button>
      </form>

      <div
        className="dropzone"
        onClick={() => fileInputRef.current?.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          processImageFile(e.dataTransfer.files?.[0]);
        }}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="image/*"
          hidden
          onChange={(e) => processImageFile(e.target.files?.[0])}
        />
        <p>{scanning ? "Running EasyOCR..." : "Click or drag a vehicle photo here"}</p>
        <small>Auto-detects Indian plates &amp; applies 5-min cooldown check</small>
      </div>

      {previewUrl && <img className="preview-img" src={previewUrl} alt="Uploaded vehicle preview" />}
    </section>
  );

  const renderRegisterCard = () => (
    <section className="card">
      <div className="card-header">
        <h2>Register New Vehicle</h2>
      </div>
      <form className="form-stack" onSubmit={handleRegister}>
        <input
          className="input"
          placeholder="Plate Number (e.g. DL01AB1234)"
          value={plate}
          onChange={(e) => setPlate(e.target.value)}
        />
        <div className="row">
          <input
            className="input"
            placeholder="Owner Name"
            value={owner}
            onChange={(e) => setOwner(e.target.value)}
          />
          <input
            className="input"
            type="number"
            placeholder="Wallet ₹"
            value={balance}
            onChange={(e) => setBalance(e.target.value)}
            style={{ maxWidth: "130px" }}
          />
        </div>
        <button className="btn" type="submit">
          Register Vehicle
        </button>
      </form>
    </section>
  );

  const renderVehiclesTable = () => (
    <section className="card">
      <div className="card-header">
        <h2>Registered Vehicles ({filteredVehicles.length})</h2>
      </div>
      <div className="table-wrap">
        {filteredVehicles.length === 0 ? (
          <div className="empty-state">No matching vehicles found.</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Plate Number</th>
                <th>Owner</th>
                <th>Wallet Balance</th>
                <th>Quick Action</th>
              </tr>
            </thead>
            <tbody>
              {filteredVehicles.map((v) => (
                <tr key={v.id}>
                  <td><span className="plate-tag">{v.plate_number}</span></td>
                  <td>{v.owner_name}</td>
                  <td style={{ fontWeight: 700, color: "#34d399" }}>
                    ₹{Number(v.wallet_balance).toFixed(2)}
                  </td>
                  <td>
                    <button
                      className="btn btn-secondary btn-sm"
                      onClick={() => handleTopUp(v.plate_number, 200)}
                    >
                      + ₹200
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );

  const renderTransactionsTable = () => (
    <section className="card">
      <div className="card-header">
        <h2>Transaction Logs ({filteredTransactions.length})</h2>
        <div className="pills">
          {["ALL", "CHARGED", "SKIPPED_COOLDOWN", "INSUFFICIENT_BALANCE", "UNREGISTERED"].map(
            (st) => (
              <button
                key={st}
                className={`pill ${statusFilter === st ? "active" : ""}`}
                onClick={() => setStatusFilter(st)}
              >
                {st.replace("_", " ")}
              </button>
            )
          )}
        </div>
      </div>
      <div className="table-wrap">
        {filteredTransactions.length === 0 ? (
          <div className="empty-state">No transactions match this filter.</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Plate Number</th>
                <th>Status</th>
                <th>Amount</th>
                <th>Timestamp</th>
              </tr>
            </thead>
            <tbody>
              {filteredTransactions.map((t) => (
                <tr key={t.id}>
                  <td><span className="plate-tag">{t.plate_number}</span></td>
                  <td><span className={`badge badge-${t.status}`}>{t.status}</span></td>
                  <td style={{ fontWeight: 700 }}>₹{Number(t.amount).toFixed(2)}</td>
                  <td style={{ color: "#94a3b8", fontSize: "12px" }}>
                    {new Date(t.timestamp + "Z").toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">A</div>
          <div>
            <div className="brand-title">ANPR Toll OS</div>
            <div className="brand-sub">Smart Highway Suite</div>
          </div>
        </div>

        <nav className="nav">
          {[
            { id: "overview", label: "Overview" },
            { id: "scanner", label: "Live Scanner" },
            { id: "vehicles", label: "Vehicles & Wallets" },
            { id: "transactions", label: "Transactions" },
          ].map((item) => (
            <button
              key={item.id}
              className={`nav-item ${activeTab === item.id ? "active" : ""}`}
              onClick={() => setActiveTab(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="status-row">
            <span className={`dot ${online ? "online" : "offline"}`} />
            {online ? "FastAPI Connected" : "Backend Offline"}
          </div>
          <div>Flat Fee: ₹100 / crossing</div>
          <div>Cooldown: 5 minutes</div>
        </div>
      </aside>

      <main className="main">
        <div className="topbar">
          <div className="search-wrap">
            <input
              placeholder="Search plate number or owner..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <div className="topbar-actions">
            <button
              className={`btn btn-sm ${autoRefresh ? "" : "btn-secondary"}`}
              onClick={() => setAutoRefresh((v) => !v)}
            >
              {autoRefresh ? "Auto-Refresh: ON" : "Auto-Refresh: OFF"}
            </button>
            <button className="btn btn-secondary btn-sm" onClick={fetchData}>
              Refresh Now
            </button>
          </div>
        </div>

        {message && (
          <div className="toast">
            <span>{message}</span>
            <button onClick={() => setMessage("")}>×</button>
          </div>
        )}

        <section className="hero-banner">
          <div className="hero-overlay">
            <div className="hero-kicker">Automatic Number Plate Recognition</div>
            <h1>Smart Toll Command Center</h1>
            <p>
              Real-time OCR plate detection, automated wallet deductions, cooldown protection, and
              unregistered scan tracking.
            </p>
          </div>
        </section>

        {activeTab === "overview" && (
          <>
            <div className="stats-grid">
              <div className="stat-card">
                <div className="stat-label">Total Revenue</div>
                <div className="stat-value green">₹{totalRevenue.toFixed(0)}</div>
                <div className="stat-meta">{chargedCount} paid crossings</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Registered Vehicles</div>
                <div className="stat-value cyan">{vehicles.length}</div>
                <div className="stat-meta">Active FASTag-style wallets</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Cooldown Skipped</div>
                <div className="stat-value amber">{cooldownCount}</div>
                <div className="stat-meta">Double-charges prevented</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Unregistered Scans</div>
                <div className="stat-value slate">{unregisteredCount}</div>
                <div className="stat-meta">Logged for review</div>
              </div>
            </div>

            <section className="card" style={{ marginBottom: "22px" }}>
              <div className="card-header">
                <h2>Scan Outcome Breakdown</h2>
                <span style={{ fontSize: "12px", color: "#64748b" }}>
                  {transactions.length} total events
                </span>
              </div>
              <div className="bar-track">
                <div
                  className="bar-seg charged"
                  style={{ width: `${(chargedCount / totalTx) * 100}%` }}
                />
                <div
                  className="bar-seg cooldown"
                  style={{ width: `${(cooldownCount / totalTx) * 100}%` }}
                />
                <div
                  className="bar-seg insufficient"
                  style={{ width: `${(insufficientCount / totalTx) * 100}%` }}
                />
                <div
                  className="bar-seg unregistered"
                  style={{ width: `${(unregisteredCount / totalTx) * 100}%` }}
                />
              </div>
              <div className="legend">
                <span><i style={{ background: "#10b981" }} />Charged ({chargedCount})</span>
                <span><i style={{ background: "#f59e0b" }} />Cooldown ({cooldownCount})</span>
                <span><i style={{ background: "#ef4444" }} />Insufficient ({insufficientCount})</span>
                <span><i style={{ background: "#64748b" }} />Unregistered ({unregisteredCount})</span>
              </div>
            </section>

            <div className="grid-2">
              {renderScannerCard()}
              {renderRegisterCard()}
            </div>

            {renderTransactionsTable()}
          </>
        )}

        {activeTab === "scanner" && <div className="grid-2">{renderScannerCard()}{renderTransactionsTable()}</div>}
        {activeTab === "vehicles" && <div className="grid-2">{renderRegisterCard()}{renderVehiclesTable()}</div>}
        {activeTab === "transactions" && renderTransactionsTable()}
      </main>
    </div>
  );
}