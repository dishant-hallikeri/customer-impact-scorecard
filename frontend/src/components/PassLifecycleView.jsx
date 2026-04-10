import { useState, useCallback } from "react";
import ExpiredPassesSection from "./ExpiredPassesSection";
import PurchasedPassesSection from "./PurchasedPassesSection";
import PotentialPurchasesSection from "./PotentialPurchasesSection";

const today = new Date().toISOString().slice(0, 10);
const weekAgo = new Date(Date.now() - 7 * 86400000).toISOString().slice(0, 10);

function addDays(dateStr, days) {
  const d = new Date(dateStr);
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

export default function PassLifecycleView() {
  const [syncEnabled, setSyncEnabled] = useState(true);

  const [expiredDates, setExpiredDates] = useState({ start: weekAgo, end: today });
  const [purchasedDates, setPurchasedDates] = useState({ start: weekAgo, end: today });

  const potentialDates = {
    start: addDays(expiredDates.start, -14),
    end: expiredDates.end,
  };

  const handleExpiredDateChange = useCallback((start, end) => {
    setExpiredDates({ start, end });
    if (syncEnabled) {
      setPurchasedDates({ start, end });
    }
  }, [syncEnabled]);

  const handlePurchasedDateChange = useCallback((start, end) => {
    setPurchasedDates({ start, end });
  }, []);

  const handleResync = () => {
    setPurchasedDates({ ...expiredDates });
    setSyncEnabled(true);
  };

  return (
    <div className="pass-section">
      <div className="lifecycle-header">
        <div>
          <h2>Pass Lifecycle Analytics</h2>
          <p className="pass-subtitle">User lifecycle tracking across expired, purchased, and potential passes</p>
        </div>
        <div className="lifecycle-sync">
          <label className="sync-toggle">
            <input
              type="checkbox"
              checked={syncEnabled}
              onChange={(e) => setSyncEnabled(e.target.checked)}
            />
            Sync dates
          </label>
          {!syncEnabled && (
            <button className="resync-btn" onClick={handleResync}>Re-sync</button>
          )}
        </div>
      </div>

      <div className="lifecycle-grid">
        <div className="lifecycle-panel">
          <h3 className="lifecycle-panel-title">Expired Passes</h3>
          <ExpiredPassesSection
            startDate={expiredDates.start}
            endDate={expiredDates.end}
            onDateChange={handleExpiredDateChange}
          />
        </div>

        <div className="lifecycle-panel">
          <h3 className="lifecycle-panel-title">Purchased Passes</h3>
          <PurchasedPassesSection
            startDate={purchasedDates.start}
            endDate={purchasedDates.end}
            onDateChange={handlePurchasedDateChange}
          />
        </div>

        <div className="lifecycle-panel">
          <h3 className="lifecycle-panel-title">Potential Purchases</h3>
          <PotentialPurchasesSection
            startDate={potentialDates.start}
            endDate={potentialDates.end}
          />
        </div>
      </div>
    </div>
  );
}
