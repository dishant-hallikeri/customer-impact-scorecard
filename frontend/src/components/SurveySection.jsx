import { useState, useEffect } from "react";
import { fetchSurvey } from "../api/client";

function RatingStars({ value }) {
  if (value == null) return <span className="survey-no-rating">--</span>;
  const stars = "\u2605".repeat(value) + "\u2606".repeat(5 - value);
  const cls = value >= 4 ? "survey-stars-good" : value >= 3 ? "survey-stars-ok" : "survey-stars-bad";
  return <span className={cls}>{stars}</span>;
}

function TestimonialCard({ t }) {
  const [slid, setSlid] = useState(false);

  return (
    <div
      className={`testimonial-slide-card ${slid ? "slid" : ""}`}
      onClick={() => setSlid(!slid)}
    >
      <div className="testimonial-slide-inner">
        <div className="testimonial-slide-front">
          <div className="testimonial-front-header">
            <RatingStars value={t.rating} />
            <span className="testimonial-front-meta">
              {t.trip_date || ""}{t.trip_slot ? ` · ${t.trip_slot}` : ""}
            </span>
          </div>
          <p className="survey-testimonial-text">&ldquo;{t.text}&rdquo;</p>
          <div className="testimonial-front-footer">
            <span className="testimonial-route-tag">{t.route_name || t.route_id}</span>
            <span className="testimonial-slide-hint">details &rsaquo;</span>
          </div>
        </div>
        <div className="testimonial-slide-back">
          <div className="testimonial-detail-row">
            <span className="testimonial-detail-label">User</span>
            <span className="testimonial-detail-value testimonial-mono">{t.user_id || "—"}</span>
          </div>
          <div className="testimonial-detail-row">
            <span className="testimonial-detail-label">Route</span>
            <span className="testimonial-detail-value">{t.route_name || t.route_id || "—"}</span>
          </div>
          {t.trip_date && (
            <div className="testimonial-detail-row">
              <span className="testimonial-detail-label">Date</span>
              <span className="testimonial-detail-value">{t.trip_date}</span>
            </div>
          )}
          {t.trip_slot && (
            <div className="testimonial-detail-row">
              <span className="testimonial-detail-label">Slot</span>
              <span className="testimonial-detail-value">{t.trip_slot}</span>
            </div>
          )}
          {t.driver_name && (
            <div className="testimonial-detail-row">
              <span className="testimonial-detail-label">Driver</span>
              <span className="testimonial-detail-value">{t.driver_name}</span>
            </div>
          )}
          {t.vehicle_no && (
            <div className="testimonial-detail-row">
              <span className="testimonial-detail-label">Bus</span>
              <span className="testimonial-detail-value testimonial-mono">{t.vehicle_no}</span>
            </div>
          )}
          {t.from_stop && (
            <div className="testimonial-detail-row">
              <span className="testimonial-detail-label">From</span>
              <span className="testimonial-detail-value">{t.from_stop}</span>
            </div>
          )}
          {t.to_stop && (
            <div className="testimonial-detail-row">
              <span className="testimonial-detail-label">To</span>
              <span className="testimonial-detail-value">{t.to_stop}</span>
            </div>
          )}
          <div className="testimonial-detail-row">
            <span className="testimonial-detail-label">Rating</span>
            <span className="testimonial-detail-value"><RatingStars value={t.rating} /></span>
          </div>
          <div className="testimonial-back-hint">&lsaquo; back</div>
        </div>
      </div>
    </div>
  );
}

export default function SurveySection({ startDate, endDate, routeIds, routeId, tripId, dayType, dayOfWeek, timeOfDay, hour }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [expandedCat, setExpandedCat] = useState(null);
  const [showTestimonials, setShowTestimonials] = useState(false);

  useEffect(() => {
    if (!startDate || !endDate) return;
    setLoading(true);
    fetchSurvey({ startDate, endDate, routeIds, routeId, tripId, dayType, dayOfWeek, timeOfDay, hour })
      .then(setData)
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [startDate, endDate, routeIds?.join(","), routeId, tripId, dayType, dayOfWeek, timeOfDay, hour]);

  if (loading) return <div className="loading">Loading survey data...</div>;
  if (!data || data.nps.total_ratings === 0) return null;

  const { nps, categories, testimonials } = data;

  return (
    <div className="survey-section">
      {/* CSAT Summary */}
      <div className="survey-nps">
        <h3>Customer Feedback</h3>
        <div className="survey-nps-cards">
          <div className="survey-nps-card">
            <div className="survey-nps-value">{nps.avg_rating}</div>
            <div className="survey-nps-label">Avg Rating</div>
          </div>
          <div className="survey-nps-card">
            <div className={`survey-nps-value ${nps.nps_score >= 50 ? "cell-good" : nps.nps_score >= 0 ? "cell-warn" : "cell-bad"}`}>
              {nps.nps_score}
            </div>
            <div className="survey-nps-label">CSAT Score</div>
          </div>
          <div className="survey-nps-card">
            <div className="survey-nps-value">{nps.total_ratings}</div>
            <div className="survey-nps-label">Total Ratings</div>
          </div>
          {nps.avg_driver_rating != null && (
            <div className="survey-nps-card">
              <div className="survey-nps-value">{nps.avg_driver_rating}</div>
              <div className="survey-nps-label">Driver Rating</div>
            </div>
          )}
        </div>

        {/* Rating Distribution Bar */}
        <div className="survey-dist">
          {["5", "4", "3", "2", "1"].map((r) => {
            const count = nps.distribution[r] || 0;
            const pct = nps.total_ratings > 0 ? (count / nps.total_ratings * 100) : 0;
            return (
              <div key={r} className="survey-dist-row">
                <span className="survey-dist-label">{r} ★</span>
                <div className="survey-dist-bar-bg">
                  <div
                    className={`survey-dist-bar survey-dist-${r}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <span className="survey-dist-count">{count}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Category Breakdown */}
      {categories.length > 0 && (
        <div className="survey-categories">
          <h3>What can be improved? <span className="table-hint">(click to expand)</span></h3>
          <div className="survey-cat-list">
            {categories.map((cat) => (
              <div key={cat.category} className="survey-cat-item">
                <div
                  className="survey-cat-header"
                  onClick={() => setExpandedCat(expandedCat === cat.category ? null : cat.category)}
                >
                  <span className="slot-expand">{expandedCat === cat.category ? "\u25BC" : "\u25B6"}</span>
                  <span className="survey-cat-name">{cat.category}</span>
                  <span className="survey-cat-count">{cat.count}</span>
                </div>
                {expandedCat === cat.category && cat.subcategories.length > 0 && (
                  <div className="survey-sub-list">
                    {cat.subcategories.map((sub) => (
                      <div key={sub.name} className="survey-sub-item">
                        <span>{sub.name}</span>
                        <span className="survey-sub-count">{sub.count}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Testimonials */}
      {testimonials.length > 0 && (
        <div className="survey-testimonials">
          <h3
            onClick={() => setShowTestimonials(!showTestimonials)}
            style={{ cursor: "pointer" }}
          >
            <span className="slot-expand">{showTestimonials ? "\u25BC" : "\u25B6"}</span>
            User Testimonials ({testimonials.length})
            <span className="table-hint"> (click card to see details)</span>
          </h3>
          {showTestimonials && (
            <div className="survey-testimonial-grid">
              {testimonials.map((t, i) => (
                <TestimonialCard key={i} t={t} />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
