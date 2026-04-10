import { useState } from "react";

export default function Sidebar({ activeSection, onNavigate }) {
  const [collapsed, setCollapsed] = useState(true);

  const sections = [
    {
      heading: null,
      items: [
        { id: "impact", label: "Customer Impact", icon: "📊" },
        { id: "buswise", label: "Buswise Performance", icon: "🚌" },
      ],
    },
    {
      heading: "Planning",
      items: [
        { id: "ops-plan", label: "Ops Plan", icon: "📋" },
        { id: "forecast", label: "Forecast", icon: "📈" },
        { id: "pass-plan", label: "Pass Plan", icon: "🎫", disabled: true },
      ],
    },
  ];

  return (
    <nav className={`sidebar${collapsed ? " sidebar-collapsed" : ""}`}>
      <button
        className="sidebar-toggle"
        onClick={() => setCollapsed(!collapsed)}
        title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
      >
        {collapsed ? "›" : "‹"}
      </button>
      {sections.map((section, si) => (
        <div key={si} className="sidebar-section">
          {section.heading && !collapsed && (
            <div className="sidebar-heading">{section.heading}</div>
          )}
          {section.heading && collapsed && <div className="sidebar-divider" />}
          {section.items.map((item) => (
            <button
              key={item.id}
              className={`sidebar-item${activeSection === item.id ? " active" : ""}${item.disabled ? " disabled" : ""}`}
              onClick={() => !item.disabled && onNavigate(item.id)}
              title={collapsed ? item.label + (item.disabled ? " (Coming Soon)" : "") : undefined}
              disabled={item.disabled}
            >
              <span className="sidebar-icon">{item.icon}</span>
              {!collapsed && (
                <span className="sidebar-label">
                  {item.label}
                  {item.disabled && <span className="sidebar-badge">Soon</span>}
                </span>
              )}
            </button>
          ))}
        </div>
      ))}
    </nav>
  );
}
