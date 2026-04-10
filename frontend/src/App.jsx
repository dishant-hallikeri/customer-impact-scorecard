import { useState, useEffect } from "react";
import Filters from "./components/Filters";
import SummaryCards from "./components/SummaryCards";
import AdherenceChart from "./components/AdherenceChart";
import RouteTable from "./components/RouteTable";
import SlotView from "./components/SlotView";
import CancellationSection from "./components/CancellationSection";
import HomeScreen from "./components/HomeScreen";
import SurveySection from "./components/SurveySection";
import LoginPage from "./components/LoginPage";
import Sidebar from "./components/Sidebar";
import BuswiseMetrics from "./components/BuswiseMetrics";
import OpsPlanSection from "./components/OpsPlanSection";
import ForecastView from "./components/ForecastView";
import ScorecardView from "./components/ScorecardView";
import { fetchScheduleAdherence, fetchTripCancellations, fetchRoutes, fetchSurvey, fetchBuswiseMetrics } from "./api/client";
import chaloBusLogo from "./assets/Chalo Bus Banner.svg";
import { ToastProvider } from "./components/shared/Toast";
import "./App.css";

const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || "";

const today = new Date().toISOString().slice(0, 10);
const weekAgo = new Date(Date.now() - 7 * 86400000).toISOString().slice(0, 10);

function loadSavedRoutes() {
  try {
    const saved = localStorage.getItem("selectedRouteIds");
    if (saved) return JSON.parse(saved);
  } catch {}
  return null;
}

const DEFAULT_FILTERS = {
  startDate: weekAgo,
  endDate: today,
  routeIds: loadSavedRoutes() || [],
  dayType: null,
  dayOfWeek: null,
  timeOfDay: null,
  hour: null,
};

export default function App() {
  // Auth state
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem("auth_user");
      return saved ? JSON.parse(saved) : null;
    } catch { return null; }
  });

  const handleLogout = () => {
    localStorage.removeItem("auth_token");
    localStorage.removeItem("auth_user");
    setUser(null);
  };

  // If Google OAuth is configured and user not logged in, show login
  if (GOOGLE_CLIENT_ID && !user) {
    return <LoginPage googleClientId={GOOGLE_CLIENT_ID} onLogin={setUser} />;
  }

  return <ToastProvider><Dashboard user={user} onLogout={handleLogout} /></ToastProvider>;
}

function Dashboard({ user, onLogout }) {
  const [section, setSection] = useState("impact"); // "impact" | "pass"
  const [page, setPage] = useState("home"); // "home" | "adherence" | "cancellation"
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [homeSummaries, setHomeSummaries] = useState({ adherence: null, cancellation: null });
  const [homeLoading, setHomeLoading] = useState(false);

  const [data, setData] = useState(null);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [drillDown, setDrillDown] = useState(null);
  const [appliedFilters, setAppliedFilters] = useState(null);
  const [bookingMetrics, setBookingMetrics] = useState({});

  // Buswise state
  const [buswiseData, setBuswiseData] = useState(null);
  const [buswiseLoading, setBuswiseLoading] = useState(false);
  const [buswiseError, setBuswiseError] = useState(null);

  // On first load, if no saved routes, default to Long routes
  useEffect(() => {
    if (loadSavedRoutes()) return;
    fetchRoutes().then((routes) => {
      const longIds = routes
        .filter((r) => r.LENGTH_CATEGORY === "Long")
        .map((r) => r.ROUTE_ID);
      localStorage.setItem("selectedRouteIds", JSON.stringify(longIds));
      setFilters((prev) => ({ ...prev, routeIds: longIds }));
    }).catch(() => {});
  }, []);

  // Fetch summaries for home screen
  const loadHomeSummaries = async () => {
    setHomeLoading(true);
    const f = { ...filters };
    try {
      const [adhRes, canRes, surveyRes] = await Promise.all([
        fetchScheduleAdherence(f).catch(() => null),
        fetchTripCancellations(f).catch(() => null),
        fetchSurvey({ startDate: f.startDate, endDate: f.endDate, routeIds: f.routeIds, dayType: f.dayType, dayOfWeek: f.dayOfWeek, timeOfDay: f.timeOfDay, hour: f.hour }).catch(() => null),
      ]);
      setHomeSummaries({
        adherence: adhRes?.summary || null,
        cancellation: canRes?.summary || null,
        survey: surveyRes?.nps || null,
      });
    } finally {
      setHomeLoading(false);
    }
  };

  // Load home summaries on mount and when filters change via Apply
  const handleHomeApply = () => {
    loadHomeSummaries();
  };

  const handleApply = async () => {
    setAppliedFilters({ ...filters });
    setDrillDown(null);

    if (page === "adherence") {
      setLoading(true);
      setError(null);
      try {
        const result = await fetchScheduleAdherence(filters);
        setData(result.data);
        setSummary(result.summary);
        setBookingMetrics(result.booking_metrics || {});
      } catch (err) {
        setError(err.response?.data?.detail || err.message);
      } finally {
        setLoading(false);
      }
    }
  };

  const handleRouteClick = (routeId, routeName) => {
    setDrillDown({ routeId, routeName });
  };

  const navigateTo = (p) => {
    setPage(p);
    setDrillDown(null);
    setData(null);
    setSummary(null);
    setError(null);
    setAppliedFilters(null);
    setBookingMetrics({});
  };

  const handleBuswiseApply = async () => {
    setBuswiseLoading(true);
    setBuswiseError(null);
    try {
      const result = await fetchBuswiseMetrics(filters);
      setBuswiseData(result);
    } catch (err) {
      setBuswiseError(err.response?.data?.detail || err.message);
    } finally {
      setBuswiseLoading(false);
    }
  };

  const handleSectionChange = (s) => {
    setSection(s);
    if (s === "impact") navigateTo("home");
  };

  return (
    <div className="app">
      <header className="dash-header">
        <div className="header-left" onClick={() => { setSection("impact"); navigateTo("home"); }} style={{ cursor: "pointer" }}>
          <img src={chaloBusLogo} alt="Chalo Bus" className="header-logo" />
          <div className="header-divider" />
          <h1>Customer Impact Scorecard</h1>
        </div>
        {user && (
          <div className="header-user">
            {user.picture && <img src={user.picture} alt="" className="header-avatar" referrerPolicy="no-referrer" />}
            <span className="header-user-name">{user.name || user.email}</span>
            <button className="logout-btn" onClick={onLogout}>Logout</button>
          </div>
        )}
      </header>

      <div className="app-body">
        <Sidebar activeSection={section} onNavigate={handleSectionChange} />

        <main className="app-content">
          {section === "impact" && (
            <>
              {page === "home" && (
                <>
                  <Filters filters={filters} onChange={setFilters} onApply={handleHomeApply} />
                  {homeLoading && <div className="loading">Loading summaries...</div>}
                  <HomeScreen
                    summaries={homeSummaries}
                    onNavigate={navigateTo}
                  />
                </>
              )}

              {page === "adherence" && (
                <>
                  <div className="page-nav">
                    <button className="back-btn" onClick={() => navigateTo("home")}>Back to Home</button>
                    <h2>On-Time Performance</h2>
                  </div>
                  <Filters filters={filters} onChange={setFilters} onApply={handleApply} />
                  {loading && <div className="loading">Loading...</div>}
                  {error && <div className="error">Error: {error}</div>}
                  {drillDown ? (
                    <>
                      <SlotView
                        routeId={drillDown.routeId}
                        routeName={drillDown.routeName}
                        startDate={filters.startDate}
                        endDate={filters.endDate}
                        onBack={() => setDrillDown(null)}
                      />
                      <SurveySection
                        startDate={filters.startDate}
                        endDate={filters.endDate}
                        routeId={drillDown.routeId}
                        dayType={filters.dayType}
                        dayOfWeek={filters.dayOfWeek}
                        timeOfDay={filters.timeOfDay}
                        hour={filters.hour}
                      />
                    </>
                  ) : (
                    <>
                      {summary && <SummaryCards summary={summary} />}
                      {data && <AdherenceChart data={data} />}
                      {data && <RouteTable data={data} bookingMetrics={bookingMetrics} onRouteClick={handleRouteClick} />}
                      {data && (
                        <SurveySection
                          startDate={filters.startDate}
                          endDate={filters.endDate}
                          routeIds={filters.routeIds}
                          dayType={filters.dayType}
                          dayOfWeek={filters.dayOfWeek}
                          timeOfDay={filters.timeOfDay}
                          hour={filters.hour}
                        />
                      )}
                    </>
                  )}
                </>
              )}

              {page === "cancellation" && (
                <>
                  <div className="page-nav">
                    <button className="back-btn" onClick={() => navigateTo("home")}>Back to Home</button>
                    <h2>Trip Cancellations</h2>
                  </div>
                  <Filters filters={filters} onChange={setFilters} onApply={() => setAppliedFilters({ ...filters })} />
                  {appliedFilters ? (
                    <CancellationSection filters={appliedFilters} />
                  ) : (
                    <div className="loading">Click Apply to load data</div>
                  )}
                </>
              )}
            </>
          )}

          {section === "buswise" && (
            <>
              <div className="page-nav">
                <h2>Buswise Performance</h2>
              </div>
              <Filters filters={filters} onChange={setFilters} onApply={handleBuswiseApply} />
              <BuswiseMetrics data={buswiseData} loading={buswiseLoading} error={buswiseError} />
            </>
          )}

          {section === "ops-plan" && <OpsPlanSection />}

          {section === "forecast" && <ScorecardView />}

          {section === "pass-plan" && (
            <div className="placeholder-section">
              <div className="placeholder-icon">🎫</div>
              <h2>Pass Plan</h2>
              <p>This section is coming soon.</p>
            </div>
          )}

        </main>
      </div>
    </div>
  );
}
