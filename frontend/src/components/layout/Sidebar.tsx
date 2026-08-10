import React from 'react'
import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard, UserCheck, FolderTree, Building2,
  ScrollText, BarChart3, ShieldCheck, Settings,
  LogOut, ScanFace, ChevronRight, FlaskConical,
} from 'lucide-react'
import { useAuthStore } from '../../store/auth'
import clsx from 'clsx'

interface NavItem {
  to: string
  icon: React.ComponentType<{ className?: string }>
  label: string
  end?: boolean
  dot?: boolean
}

interface NavGroup {
  label: string
  items: NavItem[]
}

const NAV_GROUPS: NavGroup[] = [
  {
    label: 'Asosiy',
    items: [
      { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard', end: true },
    ],
  },
  {
    label: 'Tashkilot',
    items: [
      { to: '/employees', icon: UserCheck, label: 'Hodimlar' },
      { to: '/divisions', icon: Building2, label: "Bo'limlar" },
      { to: '/projects', icon: FolderTree, label: 'Loyihalar' },
    ],
  },
  {
    label: 'Monitoring',
    items: [
      { to: '/logs', icon: ScrollText, label: 'Loglar', dot: true },
      { to: '/analytics', icon: BarChart3, label: 'Tahlil' },
    ],
  },
  {
    label: 'Vositalar',
    items: [
      { to: '/verify', icon: ShieldCheck, label: 'Tekshirish' },
      { to: '/demo', icon: FlaskConical, label: 'Demo / Test' },
      { to: '/settings', icon: Settings, label: 'Sozlamalar' },
    ],
  },
]

export default function Sidebar() {
  const { username, role, logout } = useAuthStore()

  const initial = (username?.[0] ?? 'A').toUpperCase()

  return (
    <aside className="w-60 h-screen bg-surface-1 border-r border-border flex flex-col fixed left-0 top-0 z-40">

      {/* Logo */}
      <div className="px-5 py-4 border-b border-border">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-accent to-indigo-700 flex items-center justify-center shadow-glow-sm shrink-0">
            <ScanFace className="w-4.5 h-4.5 text-white" style={{ width: 18, height: 18 }} />
          </div>
          <div>
            <p className="font-bold text-white text-sm leading-tight">NDT</p>
            <p className="text-[11px] text-muted leading-tight">Face Recognition</p>
          </div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-3 overflow-y-auto space-y-4">
        {NAV_GROUPS.map(group => (
          <div key={group.label}>
            <p className="text-[10px] font-semibold text-muted/60 uppercase tracking-widest px-2 mb-1.5">
              {group.label}
            </p>
            <div className="space-y-0.5">
              {group.items.map(({ to, icon: Icon, label, end, dot }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  className={({ isActive }) =>
                    clsx(
                      'group flex items-center gap-2.5 px-2.5 py-2 rounded-xl text-sm font-medium transition-all duration-150',
                      isActive
                        ? 'bg-accent/10 text-accent'
                        : 'text-zinc-400 hover:bg-surface-3 hover:text-zinc-100'
                    )
                  }
                >
                  {({ isActive }) => (
                    <>
                      <Icon className={clsx('w-4 h-4 shrink-0', isActive ? 'text-accent' : 'text-zinc-500 group-hover:text-zinc-300')} />
                      <span className="flex-1 truncate">{label}</span>
                      {dot && (
                        <span className="w-1.5 h-1.5 rounded-full bg-success animate-pulse shrink-0" />
                      )}
                      {isActive && <ChevronRight className="w-3 h-3 opacity-50 shrink-0" />}
                    </>
                  )}
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>


      {/* User */}
      <div className="px-3 py-3 border-t border-border">
        <div className="flex items-center gap-2.5 px-1 mb-2">
          <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-accent/30 to-indigo-700/30 border border-accent/20 flex items-center justify-center text-accent font-bold text-xs shrink-0">
            {initial}
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-xs font-medium text-white truncate">{username}</p>
            <p className="text-[11px] text-muted capitalize">{role}</p>
          </div>
        </div>
        <button
          onClick={logout}
          className="w-full flex items-center justify-center gap-2 py-1.5 rounded-xl text-xs text-zinc-500 hover:text-danger hover:bg-danger/5 transition-all"
        >
          <LogOut className="w-3.5 h-3.5" />
          Chiqish
        </button>
      </div>
    </aside>
  )
}
