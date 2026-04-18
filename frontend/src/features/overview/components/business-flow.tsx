import { Link } from '@tanstack/react-router'
import { ServerCog, PlayCircle, AlertTriangle, FileText, ShieldCheck } from 'lucide-react'

type Node = {
  title: string
  sub: string
  href: string
  icon: typeof ServerCog
}

const NODES: Node[] = [
  { title: 'Register Service', sub: 'AI service + owner', href: '/registry', icon: ServerCog },
  { title: 'Run Eval', sub: 'Quick / Full modes', href: '/monitoring', icon: PlayCircle },
  { title: 'Drift Detected', sub: 'Avg score < 0.6', href: '/monitoring', icon: AlertTriangle },
  { title: 'Open Incident', sub: 'Timeline + maintenance', href: '/incidents', icon: FileText },
  { title: 'Approve & Export', sub: 'Audit log + evidence', href: '/governance', icon: ShieldCheck },
]

export function BusinessFlow() {
  return (
    <div className='flex flex-col md:flex-row md:items-stretch gap-3 md:gap-0 w-full'>
      {NODES.map((n, i) => {
        const Icon = n.icon
        return (
          <div key={n.title} className='flex flex-col md:flex-row md:items-center md:flex-1'>
            <Link
              to={n.href}
              className='group flex-1 rounded-lg border bg-card p-4 transition-all hover:border-primary hover:shadow-md animate-in fade-in slide-in-from-left-4'
              style={{ animationDelay: `${i * 120}ms`, animationFillMode: 'backwards' }}
            >
              <div className='flex items-center gap-2 mb-1.5'>
                <div className='flex h-7 w-7 items-center justify-center rounded-md bg-primary/10 text-primary group-hover:bg-primary group-hover:text-primary-foreground transition-colors'>
                  <Icon className='h-4 w-4' />
                </div>
                <span className='text-xs text-muted-foreground tabular-nums'>0{i + 1}</span>
              </div>
              <div className='text-sm font-semibold leading-tight'>{n.title}</div>
              <div className='text-xs text-muted-foreground mt-1'>{n.sub}</div>
            </Link>
            {i < NODES.length - 1 && (
              <div
                className='flex items-center justify-center text-muted-foreground px-1 md:px-2 py-1 md:py-0 animate-in fade-in'
                style={{ animationDelay: `${i * 120 + 60}ms`, animationFillMode: 'backwards' }}
                aria-hidden='true'
              >
                <span className='hidden md:inline'>→</span>
                <span className='md:hidden'>↓</span>
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}
