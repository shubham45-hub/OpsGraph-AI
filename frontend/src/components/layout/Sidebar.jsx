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
    <aside className="w-full shrink-0 border-b border-slate-200 bg-white p-2
      md:w-64 md:border-b-0 md:border-r md:p-3 dark:border-slate-800
      dark:bg-slate-900">

      <div className="hidden items-center gap-3 md:mb-8 md:flex">
        <Activity className="text-blue-500" />

        <span className="hidden text-xl font-bold md:block">
          OpsGraph AI
        </span>
      </div>

      <nav aria-label="Workspace" className="flex gap-1 overflow-x-auto md:block md:space-y-2">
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
                `flex min-h-11 shrink-0 items-center gap-2 rounded-lg px-3 py-2 md:gap-3
                ${isActive
                  ? "bg-blue-600 text-white"
                  : "hover:bg-slate-100 dark:hover:bg-slate-800"}`
              }
            >
              <Icon size={20} />

              <span className="whitespace-nowrap text-sm md:text-base">
                {link.label}
              </span>
            </NavLink>
          );
        })}
      </nav>
    </aside>
  );
}
