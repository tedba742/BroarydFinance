import { NavLink } from "react-router-dom";
import "./SideNav.css";

const links = [
  { to: "/dashboard", label: "Dashboard", icon: "▦" },
  { to: "/bonds",     label: "Bond Yields", icon: "%" },
  { to: "/erp",       label: "ERP Signals", icon: "◈" },
  { to: "/stocks",    label: "Stocks", icon: "↗" },
  { to: "/macro",     label: "Macro", icon: "◉" },
  { to: "/insurance", label: "Insurance", icon: "⊕" },
  { to: "/analysis",  label: "AI Analysis", icon: "⚡" },
];

export default function SideNav() {
  return (
    <nav className="sidenav">
      {links.map((l) => (
        <NavLink
          key={l.to}
          to={l.to}
          className={({ isActive }) => `sidenav__link${isActive ? " sidenav__link--active" : ""}`}
        >
          <span className="sidenav__icon">{l.icon}</span>
          {l.label}
        </NavLink>
      ))}
    </nav>
  );
}
