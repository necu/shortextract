import type { PlatformInfo, Video } from '../data'

export type StatusLabel = 'Analizado' | 'Pendiente'

export const statusLabel = (v: Pick<Video, 'status'>): StatusLabel => (v.status === 'complete' ? 'Analizado' : 'Pendiente')

export const isAnalyzed = (v: Pick<Video, 'status'>): boolean => v.status === 'complete'

/** (likes + comments) / views, 0-1. null when views or likes are missing. */
export function engagement(v: Video): number | null {
  const { views, likes, comments } = v.stats
  if (!views || likes == null) return null
  return (likes + (comments ?? 0)) / views
}

export const totalDuration = (list: Video[]): number => list.reduce((s, v) => s + (v.duration_s || 0), 0)
export const totalFrames = (list: Video[]): number => list.reduce((s, v) => s + v.frames.length, 0)
export const totalViews = (list: Video[]): number => list.reduce((s, v) => s + (v.stats.views ?? 0), 0)
export const analyzedCount = (list: Video[]): number => list.filter(isAnalyzed).length

export type PlatformBar = { slug: string; label: string; count: number; views: number; duration: number }

/** Totals per platform for the overview bar chart, sorted by videos then views. */
export function platformBars(list: Video[], platforms: PlatformInfo[]): PlatformBar[] {
  return platforms
    .map((p) => {
      const own = list.filter((v) => v.platform_slug === p.slug)
      return {
        slug: p.slug,
        label: p.label,
        count: own.length,
        views: totalViews(own),
        duration: totalDuration(own),
      }
    })
    .filter((p) => p.count > 0)
    .sort((a, b) => b.count - a.count || b.views - a.views)
}

export type VideoFilters = { q: string; platform: string; status: string; language: string }
export const EMPTY_FILTERS: VideoFilters = { q: '', platform: 'all', status: 'all', language: 'all' }

export function filterVideos(list: Video[], f: VideoFilters): Video[] {
  const q = f.q.trim().toLowerCase()
  return list.filter((v) => {
    if (f.platform !== 'all' && v.platform_slug !== f.platform) return false
    if (f.status !== 'all' && v.status !== f.status) return false
    if (f.language !== 'all' && (v.language ?? 'none') !== f.language) return false
    if (!q) return true
    return [v.title, v.uploader, v.description, v.summary, v.platform, v.id].join(' ').toLowerCase().includes(q)
  })
}

export function languages(list: Video[]): Array<{ value: string; label: string }> {
  const seen = new Set<string>()
  for (const v of list) seen.add(v.language ?? 'none')
  return [...seen]
    .sort()
    .map((l) => ({ value: l, label: l === 'none' ? 'Sin voz' : l }))
}

/** Relative width 0-1 for a bar list. */
export function ratio(value: number, values: number[]): number {
  const max = Math.max(1, ...values)
  return Math.max(0.02, value / max)
}
