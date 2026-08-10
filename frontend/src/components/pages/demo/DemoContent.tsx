import { useState } from 'react'
import {
  UserPlus, UserCheck, Camera, ShieldCheck,
} from 'lucide-react'
import { EnrollTab } from './EnrollTab'
import { VerifyTab } from './VerifyTab'
import { CameraTab } from './CameraTab'
import { LiveVerifyTab } from './LiveVerifyTab'
import { PersonsPanel } from './PersonsPanel'

// ── Demo tabs ─────────────────────────────────────────────────
const DEMO_TABS = [
  { id: 'enroll',      label: 'Yuz saqlash',    icon: UserPlus   },
  { id: 'verify',      label: '1:1 Tekshirish', icon: UserCheck  },
  { id: 'camera',      label: 'Jonli kamera',   icon: Camera     },
  { id: 'live-verify', label: 'Jonli 1:1',      icon: ShieldCheck },
]

// ── DemoContent (reusable, accepts any apiKey) ────────────────
export function DemoContent({ apiKey }: { apiKey: string }) {
  const [tab, setTab]               = useState('enroll')
  const [refreshKey, setRefreshKey] = useState(0)
  const onEnrolled = () => setRefreshKey(k => k + 1)

  return (
    <div className="space-y-4">
      {/* How-to hint */}
      <div className="flex flex-col sm:flex-row gap-2 text-xs text-muted">
        {['"Yuz saqlash" da rasm va ism kiriting', 'Saqlang', 'Kamera yoki rasm bilan tekshiring'].map((s, i) => (
          <div key={i} className="flex-1 flex items-center gap-2 bg-surface-3 rounded-xl px-3 py-2">
            <span className="w-5 h-5 rounded-full bg-accent text-white text-xs flex items-center justify-center shrink-0 font-bold">{i + 1}</span>
            <span>{s}</span>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: action tabs */}
        <div className="card !p-0 overflow-hidden">
          <div className="flex border-b border-border">
            {DEMO_TABS.map(t => (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={`flex-1 flex items-center justify-center gap-1.5 py-3 text-xs sm:text-sm font-medium transition-colors ${
                  tab === t.id
                    ? 'bg-accent/10 text-accent border-b-2 border-accent'
                    : 'text-muted hover:text-white hover:bg-surface-3'
                }`}
              >
                <t.icon className="w-3.5 h-3.5 sm:w-4 sm:h-4 shrink-0" />
                <span className="hidden xs:inline sm:inline">{t.label}</span>
              </button>
            ))}
          </div>
          <div className="p-4 sm:p-5">
            {tab === 'enroll'      && <EnrollTab apiKey={apiKey} onEnrolled={onEnrolled} />}
            {tab === 'verify'      && <VerifyTab apiKey={apiKey} />}
            {tab === 'camera'      && <CameraTab apiKey={apiKey} />}
            {tab === 'live-verify' && <LiveVerifyTab apiKey={apiKey} />}
          </div>
        </div>

        {/* Right: persons panel */}
        <PersonsPanel apiKey={apiKey} refreshKey={refreshKey} />
      </div>
    </div>
  )
}
