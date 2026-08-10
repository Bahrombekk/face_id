import { FlaskConical } from 'lucide-react'
import { DemoContent } from './DemoContent'

// ── Standalone Demo page (uses JWT cookies for auth) ──
export default function Demo() {
  // JWT cookies handle auth automatically — pass empty apiKey for DemoContent compatibility
  const apiKey = ''

  return (
    <div className="p-6 space-y-6 max-w-5xl">
      <div className="flex items-center gap-3">
        <div className="w-9 h-9 rounded-xl bg-accent/10 border border-accent/20 flex items-center justify-center">
          <FlaskConical className="w-4.5 h-4.5 text-accent" style={{ width: 18, height: 18 }} />
        </div>
        <div>
          <h1 className="text-lg font-bold text-white">Demo / Test</h1>
          <p className="text-xs text-muted">Yuzni saqlash, tekshirish va jonli kamera orqali identifikatsiya</p>
        </div>
      </div>

      <DemoContent apiKey={apiKey} />
    </div>
  )
}
