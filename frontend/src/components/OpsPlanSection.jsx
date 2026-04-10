import { useState } from "react";
import FleetDashboard from "./FleetDashboard";
import AttendanceView from "./AttendanceView";
import RosterTable from "./RosterTable";
import RouteBreakdownView from "./RouteBreakdownView";
import MasterSheetView from "./MasterSheetView";
import CsvImportModal from "./CsvImportModal";
import HistoricalView from "./HistoricalView";

const TABS = [
  { id: "roster", label: "Rosters" },
  { id: "routes", label: "Routes" },
  { id: "master", label: "Master Sheet" },
  { id: "fleet", label: "Fleet" },
  { id: "attendance", label: "Attendance" },
  { id: "historical", label: "Historical" },
];

export default function OpsPlanSection() {
  const [tab, setTab] = useState("roster");
  const [showImport, setShowImport] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  const handleImportDone = () => {
    setShowImport(false);
    setRefreshKey((k) => k + 1);
  };

  return (
    <div className="ops-plan-section">
      <div className="ops-plan-header">
        <div className="ops-plan-tabs">
          {TABS.map((t) => (
            <button
              key={t.id}
              className={`tab${tab === t.id ? " active" : ""}`}
              onClick={() => setTab(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>
        <button className="ops-import-btn" onClick={() => setShowImport(true)}>
          Import CSV
        </button>
      </div>

      {tab === "roster" && <RosterTable key={`roster-${refreshKey}`} />}
      {tab === "routes" && <RouteBreakdownView key={`routes-${refreshKey}`} />}
      {tab === "master" && <MasterSheetView key={`master-${refreshKey}`} />}
      {tab === "fleet" && <FleetDashboard key={`fleet-${refreshKey}`} />}
      {tab === "attendance" && <AttendanceView key={`att-${refreshKey}`} />}
      {tab === "historical" && <HistoricalView />}

      {showImport && (
        <CsvImportModal onClose={() => setShowImport(false)} onDone={handleImportDone} />
      )}
    </div>
  );
}
