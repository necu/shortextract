const MONTHS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']

/** 233.4 M, 48.5 mil, 1.2 mil */
export function fmtCompact(n: number | null | undefined): string {
  if (n == null) return '—'
  return new Intl.NumberFormat('es', { notation: 'compact', maximumFractionDigits: 1 }).format(n)
}

/** 1.810.403 */
export function fmtNumber(n: number | null | undefined): string {
  if (n == null) return '—'
  return new Intl.NumberFormat('es').format(n)
}

/** 206 -> 3:26 */
export function fmtDuration(sec: number | null | undefined): string {
  const s = Math.round(sec ?? 0)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

/** 20261016 -> 16 oct 2026 */
export function fmtDate(ymd: string): string {
  if (!ymd || ymd.length < 8) return '—'
  const m = parseInt(ymd.slice(4, 6), 10) - 1
  return `${parseInt(ymd.slice(6, 8), 10)} ${MONTHS[m] ?? ''} ${ymd.slice(0, 4)}`.trim()
}

/** 3.5 -> 0:03.5 (timestamp label for transcripts) */
export function fmtTime(sec: number): string {
  const s = Math.max(0, sec)
  const m = Math.floor(s / 60)
  return `${m}:${(s - m * 60).toFixed(1).padStart(4, '0')}`
}

/** hh:mm:ss,mmm or mm:ss -> seconds */
export function srtToSeconds(t: string): number {
  const m = /(?:(\d+):)?(\d+):(\d+)[,.](\d+)/.exec(t.trim())
  if (!m) return 0
  return Number(m[1] ?? 0) * 3600 + Number(m[2]) * 60 + Number(m[3]) + Number(m[4]) / 1000
}

/** 0.123 -> 12 % */
export function fmtPercent(n: number | null | undefined): string {
  if (n == null) return '—'
  return `${(n * 100).toFixed(1).replace('.', ',')} %`
}

/** +1, −2, ±0 */
export function signed(n: number): string {
  if (n === 0) return '±0'
  return n > 0 ? `+${n}` : `−${Math.abs(n)}`
}

/** 1 -> "1 video", 3 -> "3 videos" */
export function plural(n: number, one: string, many: string): string {
  return `${fmtNumber(n)} ${n === 1 ? one : many}`
}
