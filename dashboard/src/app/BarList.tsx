import { cx } from '../lib/cx'

export type BarItem = { key: string; label: string; value: number; display: string; color: string; sub?: string }

/** Horizontal bars with a hairline track; no libraries, adapts to the theme. */
export function BarList({ items, label, className }: { items: BarItem[]; label: string; className?: string }) {
  const max = Math.max(1, ...items.map((i) => i.value))
  if (items.length === 0) return <p className="mt-5 text-[14px] text-muted">Sin datos para mostrar.</p>
  return (
    <ul aria-label={label} className={cx('mt-6 space-y-4', className)}>
      {items.map((it) => (
        <li key={it.key}>
          <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
            <span className="text-[14px]">{it.label}</span>
            <span className="tnum font-mono text-[12.5px] text-muted">{it.display}</span>
          </div>
          <div className="mt-1.5 flex items-center gap-3">
            <div className="h-[6px] flex-1 overflow-hidden rounded-full bg-fg/[0.08]">
              <div
                className="h-full rounded-full transition-[width] duration-700 ease-out"
                style={{ width: `${Math.max(2, (it.value / max) * 100)}%`, background: it.color }}
              />
            </div>
            {it.sub && <span className="caps tnum w-[70px] text-right text-[10px] text-muted">{it.sub}</span>}
          </div>
        </li>
      ))}
    </ul>
  )
}
