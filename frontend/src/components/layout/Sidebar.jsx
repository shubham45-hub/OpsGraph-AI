import { NavLink } from "react-router-dom";
import { permissions, useAuth } from "../../context/sessionContext";

import {
  Activity,
  LayoutDashboard,
  AlertTriangle,
  Database,
  PlusCircle,
  ShieldCheck,
  Users
} from "lucide-react";

const links = [
  {
    path: "/",
    label: "Overview",
    icon: LayoutDashboard
  },
  {
    path: "/incidents",
    label: "Incidents",
    icon: AlertTriangle
  },
  {
    path: "/incidents/new",
    label: "Create Incident",
    icon: PlusCircle,
    permission: permissions.create
  },
  {
    path: "/knowledge",
    label: "Knowledge Base",
    icon: Database
  },
  {
    path: "/remediations",
    label: "Remediation",
    icon: ShieldCheck
  },
  {
    path: "/security",
    label: "Accounts and security",
    icon: Users,
    permission: permissions.users
  },
  {
    path: "/observability",
    label: "Observability",
    icon: Activity,
    permission: permissions.users
  }
];

export default function Sidebar() {
  const { can } = useAuth();
  return (
    <aside className="w-16 shrink-0 border-r
      border-slate-200 bg-white p-3
      md:w-64 dark:border-slate-800
      dark:bg-slate-900">

      <div className="mb-8 flex items-center gap-3">
        <Activity className="text-blue-500" />

        <span className="hidden text-xl font-bold md:block">
          OpsGraph AI
        </span>
      </div>

      <nav className="space-y-2">
        {links.filter(link => !link.permission || can(link.permission)).map(link => {
          const Icon = link.icon;

          return (
            <NavLink
              key={link.path}
              to={link.path}
              end
              title={link.label}
              aria-label={link.label}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg p-3
                ${isActive
                  ? "bg-blue-600 text-white"
                  : "hover:bg-slate-100 dark:hover:bg-slate-800"}`
              }
            >
              <Icon size={20} />

              <span className="hidden md:block">
                {link.label}
              </span>
            </NavLink>
          );
        })}
      </nav>
    </aside>
  );
}
