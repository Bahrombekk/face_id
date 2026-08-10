import { useEffect, useState } from 'react'
import {
  Save, Check, RefreshCw, AlertTriangle,
  Cpu, Shield, Sliders, Webhook, Zap, Trash2,
} from 'lucide-react'
import api from '../../api/client'

const RECOGNITION_MODELS = [
  { value: 'ArcFace',      label: 'ArcFace',      desc: 'Tez va aniq — tavsiya etiladi',       badge: true },
  { value: 'Facenet512',   label: 'FaceNet 512',   desc: '512-o\'lchamli, yuqori aniqlik',       badge: false },
  { value: 'GhostFaceNet', label: 'GhostFaceNet',  desc: 'Yengil model, resurs tejovchi',        badge: false },
]
const DETECTION_MODELS = [
  { value: 'RetinaFace',   label: 'RetinaFace',    desc: 'Eng aniq detektor — tavsiya etiladi', badge: true },
  { value: 'MediaPipe',    label: 'MediaPipe',      desc: 'Tez va yengil, real-vaqt uchun',      badge: false },
  { value: 'YOLOv8-Face',  label: 'YOLOv8-Face',   desc: 'YOLO asosidagi yuz aniqlash',         badge: false },
]

function Toggle({ on, onChange }: { on: boolean; onChange: () => void }) {
  return (
    <button type="button" onClick={onChange}
      className={`relative w-11 h-6 rounded-full transition-colors shrink-0 overflow-hidden ${on ? 'bg-accent' : 'bg-surface-4'}`}>
      <span className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform ${on ? 'translate-x-5' : 'translate-x-0'}`} />
    </button>
  )
}

function ModelSelector({ selected, onChange, options }: {
  selected: string
  onChange: (v: string) => void
  options: { value: string; label: string; desc: string; badge: boolean }[]
}) {
  return (
    <div className="space-y-2">
      {options.map(opt => (
        <button key={opt.value} type="button" onClick={() => onChange(opt.value)}
          className={`w-full flex items-center gap-3 p-3 rounded-xl border transition-all text-left ${
            selected === opt.value ? 'border-accent/50 bg-accent/10' : 'border-border hover:border-zinc-600 hover:bg-surface-2'
          }`}>
          <div className={`w-4 h-4 rounded-full border-2 shrink-0 flex items-center justify-center ${
            selected === opt.value ? 'border-accent' : 'border-zinc-600'
          }`}>
            {selected === opt.value && <div className="w-2 h-2 rounded-full bg-accent" />}
          </div>
          <div className="flex-1">
            <p className={`text-sm font-medium ${selected === opt.value ? 'text-accent' : 'text-white'}`}>{opt.label}</p>
            <p className="text-xs text-muted">{opt.desc}</p>
          </div>
          {opt.badge && <span className="badge badge-green text-[10px] shrink-0">Tavsiya</span>}
        </button>
      ))}
    </div>
  )
}

function SectionHeader({ icon: Icon, title, desc }: { icon: any; title: string; desc?: string }) {
  return (
    <div className="flex items-start gap-2.5 mb-4">
      <div className="w-8 h-8 rounded-xl bg-accent/10 flex items-center justify-center shrink-0 mt-0.5">
        <Icon className="w-4 h-4 text-accent" />
      </div>
      <div>
        <h2 className="font-semibold text-white text-sm">{title}</h2>
        {desc && <p className="text-xs text-muted mt-0.5">{desc}</p>}
      </div>
    </div>
  )
}

export default function Settings() {
  const [settings, setSettings] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState('')
  const [clearing, setClearing] = useState(false)
  const [clearDone, setClearDone] = useState(false)

  useEffect(() => {
    api.get('/settings')
      .then(({ data }) => setSettings({ ...data.settings }))
      .catch(() => setError('Sozlamalar yuklanmadi'))
      .finally(() => setLoading(false))
  }, [])

  const save = async () => {
    setSaving(true); setError('')
    try {
      await api.put('/settings', { settings })
      setSaved(true)
      setTimeout(() => setSaved(false), 2500)
    } catch { setError('Saqlashda xato') }
    setSaving(false)
  }

  const set = (key: string, val: any) => setSettings((s: any) => ({ ...s, [key]: val }))

  const clearLogs = async () => {
    if (!confirm('Barcha loglar va statistikalar o\'chiriladi. Davom etasizmi?')) return
    setClearing(true)
    try {
      await api.delete('/logs')
      setClearDone(true)
      setTimeout(() => setClearDone(false), 3000)
    } catch { setError('Loglarni tozalashda xato') }
    setClearing(false)
  }

  if (loading) return (
    <div className="space-y-4 animate-pulse max-w-2xl">
      {[80, 160, 200, 180].map((h, i) => (
        <div key={i} className="bg-surface-1 border border-border rounded-2xl" style={{ height: h }} />
      ))}
    </div>
  )

  return (
    <div className="space-y-5 animate-fade-in max-w-2xl">

      {/* ── Header ── */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Sozlamalar</h1>
          <p className="text-muted text-sm mt-1">Global tizim konfiguratsiyasi</p>
        </div>
        {settings && (
          <button onClick={save} disabled={saving} className="btn-primary gap-2 px-5">
            {saved
              ? <><Check className="w-4 h-4" />Saqlandi</>
              : saving
              ? <><RefreshCw className="w-4 h-4 animate-spin" />Saqlanmoqda</>
              : <><Save className="w-4 h-4" />Saqlash</>}
          </button>
        )}
      </div>

      {error && (
        <div className="flex items-center gap-2 p-3 bg-danger/10 border border-danger/20 rounded-xl text-danger text-sm">
          <AlertTriangle className="w-4 h-4 shrink-0" />{error}
        </div>
      )}

      {settings && (
        <>
          {/* ── AI Modellari ── */}
          <div className="card">
            <SectionHeader icon={Cpu} title="AI Modellari" desc="Yuz tanish va aniqlash uchun modellar" />
            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div>
                <p className="text-xs font-medium text-muted mb-2 uppercase tracking-wide">Tanish (Recognition)</p>
                <ModelSelector
                  selected={settings.recognition_model ?? 'ArcFace'}
                  onChange={v => set('recognition_model', v)}
                  options={RECOGNITION_MODELS}
                />
              </div>
              <div>
                <p className="text-xs font-medium text-muted mb-2 uppercase tracking-wide">Aniqlash (Detection)</p>
                <ModelSelector
                  selected={settings.detection_model ?? 'RetinaFace'}
                  onChange={v => set('detection_model', v)}
                  options={DETECTION_MODELS}
                />
              </div>
            </div>
          </div>

          {/* ── Moslik sozlamalari ── */}
          <div className="card">
            <SectionHeader icon={Sliders} title="Moslik sozlamalari" desc="Yuz solishtirish chegaralari" />

            {/* Threshold */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <div>
                  <p className="text-sm font-medium text-white">Ishonch chegarasi</p>
                  <p className="text-xs text-muted mt-0.5">
                    {(settings.threshold ?? 0.45) <= 0.3 ? "Juda yumshoq — ko'p xato moslik"
                      : (settings.threshold ?? 0.45) <= 0.5 ? 'Muvozanatlangan — tavsiya etiladi'
                      : (settings.threshold ?? 0.45) <= 0.7 ? "Qattiq — ba'zi to'g'ri odamlar rad etilishi mumkin"
                      : 'Juda qattiq — faqat juda yaqin mosliklar'}
                  </p>
                </div>
                <span className="text-2xl font-bold text-accent font-mono">
                  {(settings.threshold ?? 0.45).toFixed(2)}
                </span>
              </div>
              <input type="range" min={0.1} max={0.95} step={0.05}
                value={settings.threshold ?? 0.45}
                onChange={e => set('threshold', parseFloat(e.target.value))}
                className="w-full" />
              <div className="flex justify-between text-[11px] text-muted mt-1">
                <span>0.10 — Yumshoq</span>
                <span className="text-accent/70">0.45 — Standart</span>
                <span>0.95 — Qattiq</span>
              </div>
            </div>
          </div>

          {/* ── Xavfsizlik ── */}
          <div className="card space-y-4">
            <SectionHeader icon={Shield} title="Xavfsizlik" desc="Anti-spoofing va liveness detection" />

            {/* Anti-spoofing toggle */}
            <div className={`p-3.5 rounded-xl border transition-colors ${
              settings.anti_spoofing ? 'border-accent/30 bg-accent/5' : 'border-border bg-surface-2'
            }`}>
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm font-medium text-white">Anti-Spoofing</p>
                  <p className="text-xs text-muted mt-0.5">
                    Foto, video, ekran orqali aldashni bloklash (MiniFASNet ONNX)
                  </p>
                </div>
                <Toggle on={!!settings.anti_spoofing} onChange={() => set('anti_spoofing', !settings.anti_spoofing)} />
              </div>

              {/* Spoof threshold — only when enabled */}
              {settings.anti_spoofing && (
                <div className="mt-4 pt-4 border-t border-border/50 space-y-2">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-xs font-medium text-white">Aniqlik chegarasi</p>
                      <p className="text-[11px] text-muted mt-0.5">
                        {(settings.spoof_threshold ?? 0.5) <= 0.4 ? "Yumshoq — ko'proq o'tkazadi"
                          : (settings.spoof_threshold ?? 0.5) <= 0.6 ? 'Muvozanatlangan — tavsiya'
                          : "Qattiq — ko'proq bloklaydi"}
                      </p>
                    </div>
                    <span className="text-lg font-bold text-accent font-mono">
                      {(settings.spoof_threshold ?? 0.5).toFixed(2)}
                    </span>
                  </div>
                  <input type="range" min={0.1} max={0.9} step={0.05}
                    value={settings.spoof_threshold ?? 0.5}
                    onChange={e => set('spoof_threshold', parseFloat(e.target.value))}
                    className="w-full" />
                  <div className="flex justify-between text-[10px] text-muted">
                    <span>0.10 — yumshoq</span>
                    <span className="text-accent/70">0.50 — standart</span>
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
                            onClick={() => set('spoof_engine', o.k)}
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
                    <button onClick={() => set('motion_challenge', !settings.motion_challenge)}
                      className={`relative w-11 h-6 rounded-full transition-colors shrink-0 overflow-hidden ${settings.motion_challenge ? 'bg-accent' : 'bg-surface-3'}`}>
                      <span className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform ${settings.motion_challenge ? 'translate-x-5' : 'translate-x-0'}`} />
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* Adaptive learning */}
            <div className={`p-3.5 rounded-xl border transition-colors ${
              settings.adaptive_learning ? 'border-indigo-500/30 bg-indigo-500/5' : 'border-border bg-surface-2'
            }`}>
              <div className="flex items-center justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-medium text-white">Adaptive Learning</p>
                    <span className="badge badge-indigo text-[10px]">Beta</span>
                  </div>
                  <p className="text-xs text-muted mt-0.5">
                    Har muvaffaqiyatli tanilganda embedding yangilanadi
                  </p>
                </div>
                <Toggle on={!!settings.adaptive_learning} onChange={() => set('adaptive_learning', !settings.adaptive_learning)} />
              </div>

              {settings.adaptive_learning && (
                <div className="mt-4 pt-4 border-t border-border/50 space-y-2">
                  <div className="flex items-center justify-between">
                    <p className="text-xs text-muted">Yangilanish og'irligi</p>
                    <span className="text-xs font-bold text-indigo-400 font-mono">
                      {Math.round((settings.adaptive_weight ?? 0.3) * 100)}%
                    </span>
                  </div>
                  <input type="range" min={0.05} max={0.5} step={0.05}
                    value={settings.adaptive_weight ?? 0.3}
                    onChange={e => set('adaptive_weight', parseFloat(e.target.value))}
                    className="w-full" />
                  <p className="text-[11px] text-muted">
                    Har yangilashda:{' '}
                    <span className="text-zinc-300">{Math.round((1 - (settings.adaptive_weight ?? 0.3)) * 100)}% eski</span>
                    {' + '}
                    <span className="text-indigo-400">{Math.round((settings.adaptive_weight ?? 0.3) * 100)}% yangi</span>
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* ── Webhook ── */}
          <div className="card">
            <SectionHeader icon={Webhook} title="Webhook" desc="Har operatsiyadan so'ng tashqi URL ga xabar yuboriladi" />
            <input className="input" type="url"
              placeholder="https://your-server.com/webhook"
              value={settings.webhook_url ?? ''}
              onChange={e => set('webhook_url', e.target.value || null)} />
            <p className="text-xs text-muted mt-2">
              Body:{' '}
              <code className="font-mono bg-surface-3 px-1.5 py-0.5 rounded text-[11px] text-accent/80">
                {'{ action, person_id, result, confidence }'}
              </code>
            </p>
          </div>

          {/* ── Performance ── */}
          <div className="card">
            <SectionHeader icon={Zap} title="Samaradorlik" desc="Embedding o'lchamlari va optimallashtirish" />
            <div className="flex items-center justify-between p-3 bg-surface-2 rounded-xl border border-border">
              <div>
                <p className="text-sm font-medium text-white">Embedding o'lchami</p>
                <p className="text-xs text-muted mt-0.5">Yuz vektori dimensiyasi (FaceNet512 uchun 512)</p>
              </div>
              <select
                className="input w-32 text-center font-mono"
                value={settings.embedding_dim ?? 512}
                onChange={e => set('embedding_dim', parseInt(e.target.value))}>
                <option value={128}>128</option>
                <option value={256}>256</option>
                <option value={512}>512</option>
              </select>
            </div>
          </div>

          {/* ── Xavfli zona ── */}
          <div className="card border-danger/20">
            <SectionHeader icon={Trash2} title="Xavfli zona" desc="Bu amalni ortga qaytarib bo'lmaydi" />
            <div className="flex items-center justify-between p-3 bg-danger/5 rounded-xl border border-danger/20">
              <div>
                <p className="text-sm font-medium text-white">Loglar va statistikani tozalash</p>
                <p className="text-xs text-muted mt-0.5">Barcha audit loglar, tekshiruv tarixi va hisobot ma'lumotlari o'chiriladi</p>
              </div>
              <button onClick={clearLogs} disabled={clearing} className="btn gap-2 px-4 bg-danger/10 border border-danger/30 text-danger hover:bg-danger/20 shrink-0 ml-4">
                {clearDone
                  ? <><Check className="w-4 h-4" />Tozalandi</>
                  : clearing
                  ? <><RefreshCw className="w-4 h-4 animate-spin" />Tozalanmoqda</>
                  : <><Trash2 className="w-4 h-4" />Tozalash</>}
              </button>
            </div>
          </div>

          {/* ── Bottom save ── */}
          <div className="flex items-center gap-3 pb-6">
            <button onClick={save} disabled={saving} className="btn-primary gap-2 px-6">
              {saved
                ? <><Check className="w-4 h-4" />Saqlandi!</>
                : saving
                ? <><RefreshCw className="w-4 h-4 animate-spin" />Saqlanmoqda...</>
                : <><Save className="w-4 h-4" />Saqlash</>}
            </button>
            {saved && <span className="text-sm text-success">Sozlamalar muvaffaqiyatli saqlandi</span>}
          </div>
        </>
      )}
    </div>
  )
}
