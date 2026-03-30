import { useState } from "react";

export default function Sidebar({ activeSection, onNavigate }) {
  const [collapsed, setCollapsed] = useState(true);

  const items = [
    { id: "impact", label: "Customer Impact", icon: "📊" },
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
      {items.map((item) => (
        <button
          key={item.id}
          className={`sidebar-item${activeSection === item.id ? " active" : ""}`}
          onClick={() => onNavigate(item.id)}
          title={collapsed ? item.label : undefined}
        >
          <span className="sidebar-icon">{item.icon}</span>
          {!collapsed && <span className="sidebar-label">{item.label}</span>}
        </button>
      ))}
    </nav>
  );
}
