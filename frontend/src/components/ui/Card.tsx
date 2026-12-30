import type { HTMLAttributes, ReactNode } from 'react'
import { cn } from '@/lib/utils'

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        'rounded-2xl bg-white border border-slate-200 shadow-sm',
        className
      )}
      {...props}
    />
  )
}

export function CardHeader({
  icon,
  title,
  children,
  className,
}: {
  icon?: ReactNode
  title: ReactNode
  children?: ReactNode
  className?: string
}) {
  return (
    <div
      className={cn(
        'flex items-center justify-between px-5 py-4 border-b border-slate-100',
        className
      )}
    >
      <div className="flex items-center gap-2.5">
        {icon && <span className="text-slate-500">{icon}</span>}
        <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-700">
          {title}
        </h3>
      </div>
      {children}
    </div>
  )
}

export function CardBody({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('p-5', className)} {...props} />
}
