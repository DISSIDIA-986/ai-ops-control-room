import { Badge } from '@/components/ui/badge'

const STACK = [
  { label: 'React 19 + TanStack', hint: 'Vite + Router + Query' },
  { label: 'FastAPI + SQLite', hint: 'Python 3.11 + SQLModel' },
  { label: 'Ollama qwen3.5:4b', hint: 'Local inference' },
  { label: 'DeepEval + DeepSeek', hint: 'LLM-as-judge' },
]

export function TechBadges() {
  return (
    <div className='flex flex-wrap gap-2'>
      {STACK.map((s) => (
        <Badge
          key={s.label}
          variant='secondary'
          className='px-3 py-1.5 text-xs font-medium'
          title={s.hint}
        >
          {s.label}
        </Badge>
      ))}
    </div>
  )
}
