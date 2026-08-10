export interface Employee {
  id: string
  employee_id: string
  name: string
  department: string
  position: string
  phone: string
  photo_quality: number | null
  low_quality: boolean
  no_photo: boolean
  created_at: string
  updated_at: string | null
  photo_updated_at: string | null
  project?: string
}

export interface Photo {
  id: string
  photo_b64: string
  is_current: boolean
  quality: number | null
  created_at: string
}

export interface EmployeeDetail extends Employee {
  photos: Photo[]
}

export interface ImportResult {
  employee_id: string
  name: string
  photo_quality: number | null
  low_quality: boolean
  no_photo: boolean
  error: string | null
  status: string
}

// ── Helpers ──

export function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString('uz-UZ', { day: '2-digit', month: '2-digit', year: 'numeric' })
}

export function fmtTime(iso: string) {
  return new Date(iso).toLocaleString('uz-UZ', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
}

export function fileToBase64(file: File): Promise<string> {
  return new Promise((res, rej) => {
    const reader = new FileReader()
    reader.onload = () => res(reader.result as string)
    reader.onerror = rej
    reader.readAsDataURL(file)
  })
}

export const PAGE_SIZE = 50

export const headers = () => ({} as Record<string, string>)
