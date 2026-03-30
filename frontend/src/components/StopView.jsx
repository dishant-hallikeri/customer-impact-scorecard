export default function StopView({ data, slot, date, tripId, onClose }) {
  if (!data || data.length === 0) return null;

  const lastStop = data[data.length - 1];
  const totalTravelTime = lastStop?.travel_time_min;

  return (
    <div className="stop-view">
      <div className="stop-header">
        <div>
          <h4>Stop-wise Detail</h4>
          <span className="stop-meta">
            Trip: {tripId} | Slot: {slot} | Date: {date}
            {data[0]?.vehicle_no && ` | Vehicle: ${data[0].vehicle_no}`}
          </span>
        </div>
        <button className="close-btn" onClick={onClose}>Close</button>
      </div>

      <div className="stop-table-wrapper">
        <table className="stop-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Stop Name</th>
              <th>Km from Origin</th>
              <th>Scheduled</th>
              <th>Actual</th>
              <th>Delay (min)</th>
              <th>Status</th>
              <th>Travel Time (min)</th>
              <th>Boarding / Deboarding</th>
            </tr>
          </thead>
          <tbody>
            {data.map((stop, i) => (
              <tr key={i} className={`stop-row stop-${(stop.status || "").toLowerCase().replace(" ", "-")}`}>
                <td>{stop.stop_seq}</td>
                <td>{stop.stop_name}</td>
                <td>{stop.km_from_origin !== null && stop.km_from_origin !== undefined ? stop.km_from_origin : "—"}</td>
                <td>{stop.scheduled_time || "—"}</td>
                <td>{stop.actual_time || "—"}</td>
                <td className={
                  stop.delay_min > 10 ? "cell-bad" :
                  stop.delay_min > 0 ? "cell-warn" :
                  stop.delay_min !== null ? "cell-good" : ""
                }>
                  {stop.delay_min !== null ? stop.delay_min : "—"}
                </td>
                <td>
                  <span className={`status-badge status-${(stop.status || "").toLowerCase().replace(" ", "-")}`}>
                    {stop.status || "—"}
                  </span>
                </td>
                <td>{stop.travel_time_min !== null ? stop.travel_time_min : "—"}</td>
                <td>
                  {stop.boarding || stop.attempted_bookings || stop.validated_bookings || stop.deboarding ? (
                    <>
                      {stop.boarding || stop.attempted_bookings || stop.validated_bookings ? (
                        <>
                          (<span style={{ color: "#000" }}>{stop.boarding || 0}</span>
                          {" / "}
                          <span style={{ color: "#ea580c" }}>{stop.attempted_bookings || 0}</span>
                          {" / "}
                          <span style={{ color: "#16a34a" }}>{stop.validated_bookings || 0}</span>)
                        </>
                      ) : null}
                      {(stop.boarding || stop.attempted_bookings || stop.validated_bookings) && stop.deboarding ? " | " : ""}
                      {stop.deboarding ? <span style={{ color: "#dc2626" }}>{stop.deboarding}</span> : null}
                    </>
                  ) : "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {totalTravelTime !== null && (
        <div className="stop-footer">
          Total Travel Time: <strong>{totalTravelTime} min</strong>
        </div>
      )}
    </div>
  );
}
