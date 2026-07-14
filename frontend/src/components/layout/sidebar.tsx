import React from "react";

type NavItem = {
    label: string;
    href: string;
    icon?: React.ReactNode;
};

const navItems: NavItem[] = [
    { label: "Home", href: "/" },
    { label: "Dashboard", href: "/dashboard" },
    { label: "Settings", href: "/settings" }
];

const Sidebar: React.FC = () => {
    return (
            <aside className="sidebar">
      <div className="sidebar__logo">
        My App
      </div>

      <nav className="sidebar__nav">
        {navItems.map((item) => (
          <a key={item.href} href={item.href} className="sidebar__link">
            {item.icon && <span className="sidebar__icon">{item.icon}</span>}
            {item.label}
          </a>
        ))}
      </nav>
    </aside>
    );
};

export default Sidebar; 