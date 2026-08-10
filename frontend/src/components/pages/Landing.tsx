import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ScanFace, Zap, Shield, BarChart3, Users,
  CheckCircle, ArrowRight, ChevronRight, Star, Menu, X, Copy, Check
} from 'lucide-react'
import DemoSection from './DemoSection'

export default function Landing() {
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)
  const [copied, setCopied] = useState(false)

  const copyCode = () => {
    navigator.clipboard.writeText(`curl -X POST https://your-server/api/identify \\\n  -H "x-api-key: proj-your-project-key" \\\n  -H "Content-Type: application/json" \\\n  -d '{"image": "data:image/jpeg;base64,..."}'`)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const FEATURES = [
    { icon: ScanFace, title: "Yuz ro'yxatga olish", desc: "Bir yoki ommaviy (batch) tarzda yuzlarni bazaga qo'shing. Sifat ball bilan." },
    { icon: Users,    title: '1:N Identify',         desc: "Rasm yuklang — kim ekanini bilib oling. Bo'lim bo'yicha filtrlash." },
    { icon: CheckCircle, title: '1:1 Verify',        desc: "Muayyan shaxs ekanligini tasdiqlang. Xavfsiz autentifikatsiya." },
    { icon: Shield,   title: 'Anti-Spoofing',         desc: "Foto va video hujumlardan himoya. Texture va gradient tahlili." },
    { icon: Zap,      title: 'Webhook',               desc: "Har bir so'rovda HMAC-imzolangan webhook. 3× avtomatik retry." },
    { icon: BarChart3,title: 'Real-time loglar',      desc: "WebSocket orqali jonli log oqimi. Filtrlash, statistika, grafik." },
  ]

  const PLANS = [
    { name: 'Free',       price: '$0',  period: '/oy', q: "500 so'rov",    primary: false, badge: '',
      features: ["500 so'rov/oy", '100 shaxs', 'ArcFace modeli', 'Email support'] },
    { name: 'Pro',        price: '$29', period: '/oy', q: "10 000 so'rov", primary: true,  badge: 'Mashhur',
      features: ["10 000 so'rov/oy", '1000 shaxs', 'Barcha modellar', 'Anti-spoofing', 'Webhook', 'Priority support'] },
    { name: 'Enterprise', price: '$99', period: '/oy', q: "100 000 so'rov",primary: false, badge: '',
      features: ["100 000 so'rov/oy", 'Cheksiz shaxslar', 'Barcha modellar', 'Anti-spoofing', 'Webhook', 'Dedicated support'] },
  ]

  const STEPS = [
    { n: '1', t: "Ro'yxatdan o'ting",  d: "30 soniyada kompaniya hisobingizni oching. API key darhol tayyorlanadi." },
    { n: '2', t: 'Yuzlarni enroll qiling', d: "POST /enroll ga rasm va person_id yuboring. Embedding avtomatik saqlanadi." },
    { n: '3', t: 'Identify & Verify',   d: "POST /identify — kim ekanini aniqlang. Hammasi 50ms dan tez." },
  ]

  return (
    <div className="min-h-screen bg-surface text-white overflow-x-hidden">

      {/* ── Navbar ─────────────────────────────────────────────── */}
      <nav className="sticky top-0 z-50 border-b border-border bg-surface/90 backdrop-blur-md">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-14 sm:h-16 flex items-center justify-between gap-4">

          {/* Logo */}
          <div className="flex items-center gap-2 shrink-0">
            <div className="w-7 h-7 sm:w-8 sm:h-8 rounded-lg bg-accent flex items-center justify-center">
              <ScanFace className="w-4 h-4 sm:w-5 sm:h-5 text-white" />
            </div>
            <span className="font-bold text-base sm:text-lg tracking-tight">FaceID</span>
          </div>

          {/* Desktop links */}
          <div className="hidden md:flex items-center gap-6 lg:gap-8 text-sm text-muted">
            <a href="#features" className="hover:text-white transition-colors">Imkoniyatlar</a>
            <a href="#demo"     className="hover:text-white transition-colors">Demo</a>
            <a href="#pricing"  className="hover:text-white transition-colors">Narxlar</a>
          </div>

          {/* Desktop CTA */}
          <div className="hidden md:flex items-center gap-2 lg:gap-3 shrink-0">
            <button onClick={() => navigate('/login')}
              className="text-sm text-muted hover:text-white transition-colors px-3 py-2">
              Kirish
            </button>
            <button onClick={() => navigate('/register')}
              className="btn-primary text-sm py-2 px-4">
              Boshlash <ChevronRight className="w-4 h-4" />
            </button>
          </div>

          {/* Mobile menu button */}
          <button className="md:hidden p-2 text-muted hover:text-white transition-colors"
            onClick={() => setMenuOpen(o => !o)}>
            {menuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>

        {/* Mobile dropdown */}
        {menuOpen && (
          <div className="md:hidden border-t border-border bg-surface-1 px-4 py-4 space-y-3">
            {['#features', '#demo', '#pricing'].map((href, i) => (
              <a key={href} href={href}
                className="block text-sm text-muted hover:text-white transition-colors py-1"
                onClick={() => setMenuOpen(false)}>
                {['Imkoniyatlar', 'Demo', 'Narxlar'][i]}
              </a>
            ))}
            <div className="pt-2 flex flex-col gap-2">
              <button onClick={() => { navigate('/login'); setMenuOpen(false) }}
                className="btn-secondary w-full justify-center py-2.5 text-sm">
                Kirish
              </button>
              <button onClick={() => { navigate('/register'); setMenuOpen(false) }}
                className="btn-primary w-full justify-center py-2.5 text-sm">
                Boshlash
              </button>
            </div>
          </div>
        )}
      </nav>

      {/* ── Hero ───────────────────────────────────────────────── */}
      <section className="relative pt-16 sm:pt-20 lg:pt-28 pb-12 sm:pb-16 px-4 sm:px-6 text-center overflow-hidden">
        <div className="absolute inset-0 pointer-events-none">
          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-64 h-64 sm:w-96 sm:h-96 lg:w-[600px] lg:h-[600px] bg-accent/5 rounded-full blur-3xl" />
        </div>
        <div className="max-w-3xl mx-auto relative">
          <div className="inline-flex items-center gap-2 bg-accent/10 border border-accent/20 rounded-full px-3 sm:px-4 py-1.5 text-accent text-xs sm:text-sm font-medium mb-5 sm:mb-6">
            <Zap className="w-3 h-3 sm:w-3.5 sm:h-3.5" />
            Real-time yuz tanish API
          </div>
          <h1 className="text-3xl sm:text-4xl md:text-5xl lg:text-6xl font-bold leading-tight mb-4 sm:mb-6
            bg-gradient-to-b from-white to-white/60 bg-clip-text text-transparent">
            Yuzni bir zumda tanib oling
          </h1>
          <p className="text-sm sm:text-base lg:text-lg text-muted leading-relaxed mb-8 sm:mb-10 max-w-xl sm:max-w-2xl mx-auto px-2">
            FaceID Platform — kompaniyangiz uchun tayyor yuz tanish API.
            Enroll, identify, verify. Millisekundlarda. Xavfsiz. Masshtablanuvchi.
          </p>
          <div className="flex flex-col sm:flex-row gap-3 sm:gap-4 justify-center px-4 sm:px-0">
            <button onClick={() => navigate('/register')}
              className="btn-primary py-3 px-6 sm:px-8 text-sm sm:text-base w-full sm:w-auto justify-center">
              Bepul boshlash <ArrowRight className="w-4 h-4 sm:w-5 sm:h-5" />
            </button>
            <a href="#demo"
              className="btn-secondary py-3 px-6 sm:px-8 text-sm sm:text-base w-full sm:w-auto justify-center">
              Demo ko'rish
            </a>
          </div>
          <p className="text-muted text-xs sm:text-sm mt-4 sm:mt-6">
            Kredit karta talab qilinmaydi · 500 so'rov/oy bepul
          </p>
        </div>
      </section>

      {/* ── Stats ──────────────────────────────────────────────── */}
      <section className="py-8 sm:py-10 border-y border-border">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 grid grid-cols-2 md:grid-cols-4 gap-6 sm:gap-8 text-center">
          {[
            { v: '<50ms',  l: 'Javob vaqti' },
            { v: '99.8%',  l: 'Aniqlik' },
            { v: '512-dim',l: 'Embedding' },
            { v: 'REST',   l: 'API format' },
          ].map(s => (
            <div key={s.l}>
              <div className="text-xl sm:text-2xl font-bold text-accent">{s.v}</div>
              <div className="text-muted text-xs sm:text-sm mt-1">{s.l}</div>
            </div>
          ))}
        </div>
      </section>

      {/* ── Features ───────────────────────────────────────────── */}
      <section id="features" className="py-14 sm:py-20 px-4 sm:px-6">
        <div className="max-w-5xl mx-auto">
          <div className="text-center mb-10 sm:mb-14">
            <h2 className="text-2xl sm:text-3xl font-bold mb-3 sm:mb-4">Nima qila oladi?</h2>
            <p className="text-muted text-sm sm:text-base">Faqat API key bilan butun yuz tanish tizimingizni qurib oling</p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 sm:gap-5">
            {FEATURES.map(f => (
              <div key={f.title} className="card group hover:border-accent/30 transition-colors">
                <div className="w-9 h-9 sm:w-10 sm:h-10 rounded-xl bg-accent/10 flex items-center justify-center mb-3 sm:mb-4 group-hover:bg-accent/20 transition-colors">
                  <f.icon className="w-4 h-4 sm:w-5 sm:h-5 text-accent" />
                </div>
                <h3 className="font-semibold text-sm sm:text-base mb-1.5 sm:mb-2">{f.title}</h3>
                <p className="text-muted text-xs sm:text-sm leading-relaxed">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <DemoSection />

      {/* ── How it works ───────────────────────────────────────── */}
      <section className="py-14 sm:py-20 px-4 sm:px-6">
        <div className="max-w-4xl mx-auto">
          <h2 className="text-2xl sm:text-3xl font-bold text-center mb-10 sm:mb-14">Qanday ishlaydi?</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-8 sm:gap-6">
            {STEPS.map((s, i) => (
              <div key={s.n} className="text-center relative">
                {i < STEPS.length - 1 && (
                  <div className="hidden sm:block absolute top-6 left-[calc(50%+24px)] right-0 h-px bg-border" />
                )}
                <div className="w-12 h-12 rounded-2xl bg-accent flex items-center justify-center text-xl font-bold mx-auto mb-4 sm:mb-5 relative z-10">
                  {s.n}
                </div>
                <h3 className="font-semibold text-base sm:text-lg mb-2">{s.t}</h3>
                <p className="text-muted text-xs sm:text-sm leading-relaxed">{s.d}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Code example ───────────────────────────────────────── */}
      <section className="py-10 sm:py-12 px-4 sm:px-6 bg-surface-2">
        <div className="max-w-2xl mx-auto">
          <h3 className="text-center font-semibold text-base sm:text-lg mb-5 sm:mb-6 text-muted">
            Faqat bir necha qator kod
          </h3>
          <div className="relative">
            <button onClick={copyCode}
              className="absolute top-3 right-3 p-2 rounded-lg bg-surface-2 hover:bg-surface-4 text-muted hover:text-white transition-colors z-10">
              {copied ? <Check className="w-4 h-4 text-success" /> : <Copy className="w-4 h-4" />}
            </button>
            <pre className="bg-surface-3 border border-border rounded-xl sm:rounded-2xl p-4 sm:p-6 text-xs sm:text-sm font-mono overflow-auto text-green-400 leading-relaxed">
{`curl -X POST https://your-server/api/identify \\
  -H "x-api-key: proj-your-project-key" \\
  -H "Content-Type: application/json" \\
  -d '{"image": "data:image/jpeg;base64,..."}'

# Javob:
{
  "found": true,
  "matches": [
    {"person_id": "john_doe", "confidence": 0.97}
  ],
  "face_detected": true,
  "liveness_score": 0.89
}`}
            </pre>
          </div>
        </div>
      </section>

      {/* ── Pricing ────────────────────────────────────────────── */}
      <section id="pricing" className="py-14 sm:py-20 px-4 sm:px-6">
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-10 sm:mb-14">
            <h2 className="text-2xl sm:text-3xl font-bold mb-3 sm:mb-4">Narxlar</h2>
            <p className="text-muted text-sm sm:text-base">Hech qanday yashirin to'lovlar yo'q</p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 sm:gap-6">
            {PLANS.map(p => (
              <div key={p.name}
                className={`card relative flex flex-col ${p.primary ? 'border-accent bg-accent/5 sm:scale-105' : 'border-border'}`}>
                {p.badge && (
                  <div className="absolute -top-3 left-1/2 -translate-x-1/2 bg-accent text-white text-xs font-bold px-3 py-1 rounded-full flex items-center gap-1 whitespace-nowrap">
                    <Star className="w-3 h-3" /> {p.badge}
                  </div>
                )}
                <div className="text-center mb-5 sm:mb-6">
                  <div className="text-muted text-xs sm:text-sm mb-1">{p.name}</div>
                  <div className="text-2xl sm:text-3xl font-bold">
                    {p.price}<span className="text-muted text-sm font-normal">{p.period}</span>
                  </div>
                  <div className="text-accent text-xs sm:text-sm mt-1">{p.q}</div>
                </div>
                <ul className="space-y-2 sm:space-y-2.5 mb-5 sm:mb-6 flex-1">
                  {p.features.map(f => (
                    <li key={f} className="flex items-center gap-2 text-xs sm:text-sm text-muted">
                      <CheckCircle className="w-3.5 h-3.5 sm:w-4 sm:h-4 text-success shrink-0" />
                      {f}
                    </li>
                  ))}
                </ul>
                <button onClick={() => navigate('/register')}
                  className={`w-full justify-center py-2.5 text-sm ${p.primary ? 'btn-primary' : 'btn-secondary'}`}>
                  Boshlash
                </button>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── CTA ────────────────────────────────────────────────── */}
      <section className="py-14 sm:py-20 px-4 sm:px-6 text-center bg-surface-2">
        <div className="max-w-xl mx-auto">
          <h2 className="text-2xl sm:text-3xl font-bold mb-3 sm:mb-4">Hoziroq boshlang</h2>
          <p className="text-muted text-sm sm:text-base mb-7 sm:mb-8">
            30 soniyada ro'yxatdan o'ting. Kredit karta kerak emas.
          </p>
          <button onClick={() => navigate('/register')}
            className="btn-primary py-3 px-8 sm:px-10 text-sm sm:text-base w-full sm:w-auto justify-center">
            Bepul hisob ochish <ArrowRight className="w-4 h-4 sm:w-5 sm:h-5" />
          </button>
        </div>
      </section>

      {/* ── Footer ─────────────────────────────────────────────── */}
      <footer className="border-t border-border py-6 sm:py-8 px-4 sm:px-6 text-center text-muted">
        <div className="flex items-center justify-center gap-2 mb-2">
          <ScanFace className="w-4 h-4 text-accent" />
          <span className="font-semibold text-white text-sm">FaceID Platform</span>
        </div>
        <p className="text-xs sm:text-sm">© 2026 FaceID. Barcha huquqlar himoyalangan.</p>
      </footer>
    </div>
  )
}
