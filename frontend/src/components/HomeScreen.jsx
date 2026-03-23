export default function HomeScreen({ summaries, onNavigate }) {
  const { adherence, cancellation, survey } = summaries;

  return (
    <div className="home-grid">
      <div className="home-card" onClick={() => onNavigate("adherence")}>
        <div className="home-card-icon">🕐</div>
        <h3>On-Time Performance</h3>
        <p className="home-card-desc">Schedule adherence, delays, and travel time across routes</p>
        {adherence ? (
          <div className="home-card-stats">
            <div className="home-stat">
              <span className="home-stat-value">{(adherence.avg_on_time_perc * 100)?.toFixed(1)}%</span>
              <span className="home-stat-label">On Time</span>
            </div>
            <div className="home-stat">
              <span className="home-stat-value">{(adherence.avg_delayed_perc * 100)?.toFixed(1)}%</span>
              <span className="home-stat-label">Delayed</span>
            </div>
            <div className="home-stat">
              <span className="home-stat-value">{adherence.total_bookings?.toLocaleString()}</span>
              <span className="home-stat-label">Bookings</span>
            </div>
            {survey && survey.total_ratings > 0 && (
              <>
                <div className="home-stat">
                  <span className="home-stat-value">{survey.avg_rating}</span>
                  <span className="home-stat-label">Avg Rating</span>
                </div>
                <div className="home-stat">
                  <span className="home-stat-value">{survey.nps_score}</span>
                  <span className="home-stat-label">CSAT</span>
                </div>
              </>
            )}
          </div>
        ) : (
          <div className="home-card-empty">Click Apply to load summary</div>
        )}
        <span className="home-card-arrow">→</span>
      </div>

      <div className="home-card" onClick={() => onNavigate("cancellation")}>
        <div className="home-card-icon">🚫</div>
        <h3>Trip Cancellations</h3>
        <p className="home-card-desc">Cancelled trips, impacted bookings, and route-wise breakdown</p>
        {cancellation ? (
          <div className="home-card-stats">
            <div className="home-stat">
              <span className="home-stat-value">{cancellation.total_cancelled}</span>
              <span className="home-stat-label">Cancelled</span>
            </div>
            <div className="home-stat">
              <span className="home-stat-value">{cancellation.cancellation_rate}%</span>
              <span className="home-stat-label">Cancel Rate</span>
            </div>
            <div className="home-stat">
              <span className="home-stat-value">{cancellation.total_impacted_bookings?.toLocaleString()}</span>
              <span className="home-stat-label">Impacted Bookings</span>
            </div>
          </div>
        ) : (
          <div className="home-card-empty">Click Apply to load summary</div>
        )}
        <span className="home-card-arrow">→</span>
      </div>
    </div>
  );
}
