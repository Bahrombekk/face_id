import {
  Check, Loader2, ExternalLink, Shield, SlidersHorizontal, BookOpen,
} from 'lucide-react'
import type { ProjectSettings } from './types'
import { ALL_APIS, METHOD_STYLES, API_GROUPS } from './types'

interface Props {
  projectKey: string
  settings: ProjectSettings
  setSettings: React.Dispatch<React.SetStateAction<ProjectSettings>>
  savingSettings: boolean
  settingsMsg: string
  toggleApi: (api_name: string) => void
  toggleGroup: (groupKeys: string[]) => void
  saveSettings: () => void
}

export default function ProjectSettingsTab({
  projectKey, settings, setSettings, savingSettings, settingsMsg,
  toggleApi, toggleGroup, saveSettings,
}: Props) {
  const swaggerUrl = `${window.location.origin}/api/project-docs/${projectKey}`
  const enabledCount = settings.enabled_apis.length

  return (
    <div className="space-y-5 max-w-2xl">

      {/* ── API Ruxsatlar ── */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="w-4 h-4 text-muted" />
            <h2 className="font-semibold text-white">API Ruxsatlar</h2>
            <span className="badge badge-indigo">{enabledCount}/{ALL_APIS.length}</span>
          </div>
          <div className="flex gap-2">
            <button onClick={() => setSettings(s => ({ ...s, enabled_apis: ALL_APIS }))}
              className="text-xs text-muted hover:text-accent transition-colors px-2 py-1 rounded-lg hover:bg-accent/10">
              Barchasini yoqish
            </button>
            <button onClick={() => setSettings(s => ({ ...s, enabled_apis: [] }))}
              className="text-xs text-muted hover:text-danger transition-colors px-2 py-1 rounded-lg hover:bg-danger/10">
              O'chirish
            </button>
          </div>
        </div>

        {API_GROUPS.map(group => {
          const groupKeys = group.items.map(i => i.key)
          const allOn = groupKeys.every(k => settings.enabled_apis.includes(k))
          const someOn = groupKeys.some(k => settings.enabled_apis.includes(k))
          return (
            <div key={group.label} className="overflow-hidden rounded-2xl border border-border">
              {/* Group header */}
              <div className="flex items-center justify-between px-4 py-2.5 bg-surface-2/60 border-b border-border">
                <div className="flex items-center gap-2">
                  <span className="text-base leading-none">{group.icon}</span>
                  <span className={`text-sm font-semibold ${group.accent}`}>{group.label}</span>
                  <span className="text-xs text-muted">
                    ({groupKeys.filter(k => settings.enabled_apis.includes(k)).length}/{groupKeys.length})
                  </span>
                </div>
                <div className="flex items-center gap-3">
                  <a href={swaggerUrl} target="_blank" rel="noopener noreferrer"
                    className="flex items-center gap-1 text-xs text-muted hover:text-accent transition-colors">
                    <BookOpen className="w-3 h-3" />
                    Swagger
                  </a>
                  <button onClick={() => toggleGroup(groupKeys)}
                    className={`relative w-9 h-5 rounded-full transition-colors shrink-0 overflow-hidden ${allOn ? 'bg-accent' : someOn ? 'bg-accent/40' : 'bg-surface-3'}`}>
                    <span className={`absolute top-0.5 left-0.5 w-4 h-4 bg-white rounded-full shadow transition-transform ${allOn ? 'translate-x-4' : 'translate-x-0'}`} />
                  </button>
                </div>
              </div>

              {/* Items */}
              {group.items.map(({ key: api_name, label, method, path, desc }) => {
                const on = settings.enabled_apis.includes(api_name)
                return (
                  <div key={api_name}
                    className={`flex items-center gap-3 px-4 py-3 border-b border-border/40 last:border-0 transition-colors cursor-pointer group ${on ? 'hover:bg-surface-2/40' : 'opacity-45 hover:opacity-70'}`}
                    onClick={() => toggleApi(api_name)}>
                    {/* Checkbox */}
                    <div className={`w-4.5 h-4.5 rounded border-2 flex items-center justify-center shrink-0 transition-all ${on ? 'bg-accent border-accent' : 'border-border/60'}`}
                      style={{ width: 18, height: 18 }}>
                      {on && <Check className="w-2.5 h-2.5 text-white" />}
                    </div>
                    {/* Method badge */}
                    <span className={`text-[10px] font-bold font-mono px-1.5 py-0.5 rounded-md shrink-0 ${METHOD_STYLES[method] ?? ''}`}>
                      {method}
                    </span>
                    {/* Path + label */}
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="text-white text-sm font-medium">{label}</span>
                        <code className="text-xs text-muted/70 font-mono">{path}</code>
                      </div>
                      <p className="text-xs text-muted/60 mt-0.5 truncate">{desc}</p>
                    </div>
                    {/* Swagger link */}
                    <a href={swaggerUrl} target="_blank" rel="noopener noreferrer"
                      onClick={e => e.stopPropagation()}
                      className="opacity-0 group-hover:opacity-100 transition-opacity text-muted hover:text-accent shrink-0 p-1"
                      title="Swagger'da ko'rish">
                      <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  </div>
                )
              })}
            </div>
          )
        })}
      </div>

      {/* ── Threshold + Anti-spoofing ── */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Threshold */}
        <div className="card space-y-4">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="w-4 h-4 text-muted" />
            <h3 className="text-sm font-semibold text-white">Aniqlash chegarasi</h3>
          </div>
          <div className="text-center py-2">
            <span className="text-3xl font-bold text-accent font-mono">{settings.threshold.toFixed(2)}</span>
            <p className="text-xs text-muted mt-1">threshold</p>
          </div>
          <input type="range" min={0.3} max={0.9} step={0.01}
            value={settings.threshold}
            onChange={e => setSettings(s => ({ ...s, threshold: parseFloat(e.target.value) }))}
            className="w-full accent-accent" />
          <div className="flex justify-between text-[10px] text-muted">
            <span>0.30 — yumshoq</span>
            <span>0.90 — qat'iy</span>
          </div>
          <p className="text-xs text-muted/60 leading-relaxed">
            Past qiymat — ko'proq mos topadi, xato ko'proq. Yuqori — aniqroq, lekin qattiq.
          </p>
        </div>

        {/* Anti-spoofing */}
        <div className="card space-y-4">
          <div className="flex items-center gap-2">
            <Shield className="w-4 h-4 text-muted" />
            <h3 className="text-sm font-semibold text-white">Anti-Spoofing</h3>
          </div>
          <div className="flex items-center justify-between p-3 rounded-xl bg-surface-2 border border-border">
            <div>
              <p className="text-sm font-medium text-white">
                {settings.anti_spoofing ? 'Yoqilgan' : "O'chirilgan"}
              </p>
              <p className="text-xs text-muted mt-0.5">
                {settings.anti_spoofing ? 'Foto/video bilan aldash bloklanadi' : 'Liveness tekshiruvsiz ishlaydi'}
              </p>
            </div>
            <button onClick={() => setSettings(s => ({ ...s, anti_spoofing: !s.anti_spoofing }))}
              className={`relative w-11 h-6 rounded-full transition-colors shrink-0 overflow-hidden ${settings.anti_spoofing ? 'bg-accent' : 'bg-surface-3'}`}>
              <span className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform ${settings.anti_spoofing ? 'translate-x-5' : 'translate-x-0'}`} />
            </button>
          </div>

          {settings.anti_spoofing && (
            <div className="space-y-2 pt-1">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs font-medium text-white">Aniqlik chegarasi</p>
                  <p className="text-[11px] text-muted mt-0.5">
                    {(settings.spoof_threshold ?? 0.5) <= 0.4
                      ? 'Yumshoq — ko\'proq o\'tkazadi'
                      : (settings.spoof_threshold ?? 0.5) <= 0.6
                      ? 'Muvozanatlangan — tavsiya'
                      : 'Qattiq — ko\'proq bloklaydi'}
                  </p>
                </div>
                <span className="text-lg font-bold text-accent font-mono">
                  {(settings.spoof_threshold ?? 0.5).toFixed(2)}
                </span>
              </div>
              <input
                type="range" min={0.1} max={0.9} step={0.05}
                value={settings.spoof_threshold ?? 0.5}
                onChange={e => setSettings(s => ({ ...s, spoof_threshold: parseFloat(e.target.value) }))}
                className="w-full accent-accent"
              />
              <div className="flex justify-between text-[10px] text-muted">
                <span>0.10 — yumshoq</span>
                <span>0.50 — standart</span>
                <span>0.90 — qattiq</span>
              </div>
              <div className="flex items-center gap-2 px-3 py-2 bg-warning/10 border border-warning/20 rounded-xl mt-1">
                <span className="text-xs text-warning">⚠ Kamera kerak — statik rasmdan ishlamaydi</span>
              </div>

              {/* Engine tanlash */}
              <div className="mt-4 pt-4 border-t border-border/50 space-y-2">
                <p className="text-xs font-medium text-white">Aniqlash modeli</p>
                <div className="grid grid-cols-3 gap-1.5">
                  {([
                    { k: 'ensemble', t: 'Ensemble', d: 'Tez (~5ms)' },
                    { k: 'flip',     t: 'FLIP',     d: 'Kuchli (~0.1s)' },
                    { k: 'both',     t: 'Ikkalasi', d: 'Eng qattiq' },
                  ] as const).map(o => {
                    const active = (settings.spoof_engine ?? 'ensemble') === o.k
                    return (
                      <button key={o.k} type="button"
                        onClick={() => setSettings(s => ({ ...s, spoof_engine: o.k }))}
                        className={`px-2 py-2 rounded-lg border text-center transition-colors ${
                          active ? 'border-accent bg-accent/10 text-accent' : 'border-border bg-surface-2 text-muted hover:border-accent/40'
                        }`}>
                        <span className="block text-xs font-semibold">{o.t}</span>
                        <span className="block text-[10px] opacity-70">{o.d}</span>
                      </button>
                    )
                  })}
                </div>
                <p className="text-[11px] text-muted">
                  {(settings.spoof_engine ?? 'ensemble') === 'ensemble'
                    ? 'MiniFASNet ansambl — tez, kundalik foydalanish uchun.'
                    : (settings.spoof_engine ?? 'ensemble') === 'flip'
                    ? 'FLIP (CLIP) — ekran-replayni yaxshiroq tutadi, sekinroq.'
                    : 'Ensemble + FLIP birga — eng qattiq himoya, sekinroq.'}
                </p>
              </div>

              {/* Harakat ko'rsatmasi (yashirin challenge) */}
              <div className="mt-4 pt-4 border-t border-border/50 flex items-center justify-between">
                <div>
                  <p className="text-xs font-medium text-white">Harakat ko'rsatmasi</p>
                  <p className="text-[11px] text-muted mt-0.5">
                    Liveness'da tasodifiy "chapga qarang / yaqinroq keling" ko'rsatmasi —
                    video-replay hujumiga qarshi eng kuchli himoya
                  </p>
                </div>
                <button onClick={() => setSettings(s => ({ ...s, motion_challenge: !s.motion_challenge }))}
                  className={`relative w-11 h-6 rounded-full transition-colors shrink-0 overflow-hidden ${settings.motion_challenge ? 'bg-accent' : 'bg-surface-3'}`}>
                  <span className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform ${settings.motion_challenge ? 'translate-x-5' : 'translate-x-0'}`} />
                </button>
              </div>
            </div>
          )}

          {!settings.anti_spoofing && (
            <p className="text-xs text-muted/60 leading-relaxed">
              MiniFASNetV2SE ONNX modeli har bir so'rovda liveness tekshiradi.
              Yoqilganda kamera orqali real yuz talab qilinadi.
            </p>
          )}
        </div>
      </div>

      {/* ── Save ── */}
      <div className="flex items-center gap-3 pt-1">
        <button onClick={saveSettings} disabled={savingSettings}
          className="btn-primary gap-2 min-w-[120px]">
          {savingSettings
            ? <><Loader2 className="w-4 h-4 animate-spin" />Saqlanmoqda...</>
            : 'Saqlash'}
        </button>
        {settingsMsg && (
          <span className={`text-sm font-medium ${settingsMsg.startsWith('\u2713') ? 'text-success' : 'text-danger'}`}>
            {settingsMsg}
          </span>
        )}
      </div>
    </div>
  )
}
