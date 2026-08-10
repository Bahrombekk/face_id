export interface Project {
  id: string; name: string; key: string; description: string | null
  settings: ProjectSettings; member_count: number; division_count: number; created_at: string
}
export interface ProjectSettings {
  enabled_apis: string[]
  threshold: number
  anti_spoofing: boolean
  spoof_threshold: number
  spoof_engine?: 'ensemble' | 'flip' | 'both'
  motion_challenge?: boolean
}
export interface Division {
  id: string; name: string; slug: string; member_count: number; created_at: string
}
export interface Member {
  person_id: string
  metadata: any
  created_at: string
  division_name: string | null
  division_slug: string | null
  source: 'division' | 'direct'
}

export const ALL_APIS = [
  'enroll','enroll_batch','verify','identify',
  'compare_faces',
  'employees_read','employees_write','employees_delete',
  'persons_read','persons_delete',
  'logs_read',
]

export const METHOD_STYLES: Record<string, string> = {
  GET:    'bg-emerald-500/15 text-emerald-400 border border-emerald-500/20',
  POST:   'bg-indigo-500/15 text-indigo-400 border border-indigo-500/20',
  PUT:    'bg-amber-500/15 text-amber-400 border border-amber-500/20',
  DELETE: 'bg-red-500/15 text-red-400 border border-red-500/20',
}

export const API_GROUPS = [
  {
    label: 'Yuz aniqlash',
    icon: '\u{1F9E0}',
    accent: 'text-indigo-400',
    items: [
      { key: 'enroll',       label: 'Enroll',       method: 'POST',   path: '/enroll',         desc: 'Yuzni tizimga ro\'yxatdan o\'tkazish' },
      { key: 'enroll_batch', label: 'Enroll Batch', method: 'POST',   path: '/enroll/batch',   desc: 'Bir vaqtda ko\'p yuzni saqlash' },
      { key: 'verify',       label: 'Verify',       method: 'POST',   path: '/verify',         desc: '1:1 — berilgan yuz ID bilan mos kelishini tekshirish' },
      { key: 'identify',     label: 'Identify',     method: 'POST',   path: '/identify',       desc: '1:N — yuzni butun bazadan qidirish' },
    ],
  },
  {
    label: 'Yuz tahlili',
    icon: '\u{1F9EA}',
    accent: 'text-sky-400',
    items: [
      { key: 'compare_faces', label: 'Compare Faces', method: 'POST', path: '/compare-faces', desc: '1 rasmni bir nechta rasm bilan solishtirish (base64/URL yoki fayl)' },
    ],
  },
  {
    label: 'Hodimlar',
    icon: '\u{1F465}',
    accent: 'text-emerald-400',
    items: [
      { key: 'employees_read',   label: 'Read',   method: 'GET',    path: '/employees',         desc: 'Hodimlar ro\'yxatini ko\'rish va qidirish' },
      { key: 'employees_write',  label: 'Write',  method: 'POST',   path: '/employees/import',  desc: 'JSON import, rasm yangilash' },
      { key: 'employees_delete', label: 'Delete', method: 'DELETE', path: '/employees/{id}',    desc: 'Hodimni tizimdan o\'chirish' },
    ],
  },
  {
    label: 'Shaxslar',
    icon: '\u{1F50D}',
    accent: 'text-purple-400',
    items: [
      { key: 'persons_read',   label: 'Read',   method: 'GET',    path: '/persons',       desc: 'Shaxslar, dublikatlar va embeddinglarni ko\'rish' },
      { key: 'persons_delete', label: 'Delete', method: 'DELETE', path: '/persons/{id}',  desc: 'Shaxs va uning embeddinglarini o\'chirish' },
    ],
  },
  {
    label: 'Loglar',
    icon: '\u{1F4CB}',
    accent: 'text-amber-400',
    items: [
      { key: 'logs_read', label: 'Read', method: 'GET', path: '/logs', desc: 'Audit loglar, statistika va real-vaqt oqim' },
    ],
  },
]
