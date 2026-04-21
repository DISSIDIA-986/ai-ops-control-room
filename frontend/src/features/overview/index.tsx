import { useState } from 'react'
import { Link, useNavigate } from '@tanstack/react-router'
import { PlayCircle, AlertTriangle, Zap, Lock, UserCheck, ZoomIn } from 'lucide-react'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { TechBadges } from './components/tech-badges'
import { BusinessFlow } from './components/business-flow'

type DiagramKey = 'system' | 'product' | 'eval' | 'schema'

const DIAGRAMS: Record<DiagramKey, { src: string; title: string; caption: string }> = {
  system: {
    src: '/diagrams/system-architecture.svg',
    title: 'System Architecture',
    caption: 'React 19 frontend → FastAPI backend → SQLite + Ollama. Langfuse observability overlay.',
  },
  product: {
    src: '/diagrams/product-architecture.svg',
    title: 'Product Architecture',
    caption: 'Business view: operator registers a service, runs eval, triages incidents, exports compliance evidence.',
  },
  eval: {
    src: '/diagrams/eval-flow.svg',
    title: 'Evaluation Pipeline',
    caption: 'Golden QA → Local LLM → Async DeepSeek judges (Relevancy / Factuality / Policy Adherence) → Drift detection.',
  },
  schema: {
    src: '/diagrams/erd.svg',
    title: 'Data Model (ERD)',
    caption: '8 SQLite tables: services catalog at the hub, with incidents, metrics, and the eval pipeline hanging off it. Users and audit_log track identity and activity.',
  },
}

function DiagramCard({ diagram }: { diagram: typeof DIAGRAMS[DiagramKey] }) {
  const [open, setOpen] = useState(false)
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <button
          type='button'
          className='group relative block w-full rounded-lg border bg-card overflow-hidden transition-all hover:border-primary hover:shadow-lg'
          aria-label={`Enlarge ${diagram.title}`}
        >
          <img
            src={diagram.src}
            alt={diagram.title}
            className='w-full h-auto'
            loading='lazy'
          />
          <div className='absolute top-3 right-3 flex items-center gap-1 rounded-md bg-background/80 backdrop-blur px-2 py-1 text-xs text-muted-foreground opacity-0 group-hover:opacity-100 transition-opacity'>
            <ZoomIn className='h-3 w-3' /> Click to enlarge
          </div>
        </button>
      </DialogTrigger>
      <DialogContent className='max-w-[95vw] sm:max-w-[95vw] max-h-[95vh] p-4 overflow-auto'>
        <DialogHeader>
          <DialogTitle>{diagram.title}</DialogTitle>
        </DialogHeader>
        <img src={diagram.src} alt={diagram.title} className='w-full h-auto' />
      </DialogContent>
    </Dialog>
  )
}

const EVAL_STEPS = [
  { n: '1', label: 'Health Check', sub: 'Ollama /api/tags' },
  { n: '2', label: 'Load Golden QA', sub: '18 curated Q&A' },
  { n: '3', label: 'Generate', sub: 'cache-or-Ollama' },
  { n: '4', label: 'Build Test Cases', sub: 'LLMTestCase' },
  { n: '5', label: 'Async Judge × 3', sub: 'DeepSeek via DeepEval' },
  { n: '6', label: 'Aggregate + Drift', sub: 'avg < 0.6 → flag' },
]

export function Overview() {
  const navigate = useNavigate()

  const runQuickEval = () => {
    navigate({ to: '/monitoring', search: { quick: '1' } as never })
  }

  return (
    <>
      <Header>
        <div className='flex items-center justify-between w-full'>
          <h1 className='text-xl font-bold'>Overview</h1>
        </div>
      </Header>
      <Main>
        {/* Section 1: Hero */}
        <section className='py-10 md:py-14 animate-in fade-in slide-in-from-bottom-4 duration-500'>
          <div className='max-w-4xl'>
            <h1 className='text-4xl md:text-5xl font-bold tracking-tight'>
              AI Ops Control Room
            </h1>
            <p className='mt-4 text-lg text-muted-foreground leading-relaxed'>
              Catch silent LLM drift with local inference + judge-based evaluation, and route detection
              into incident triage and governance evidence.
            </p>
            <div className='mt-6'>
              <TechBadges />
            </div>
            <div className='mt-8 flex flex-wrap gap-3'>
              <Button size='lg' onClick={runQuickEval} className='gap-2'>
                <PlayCircle className='h-5 w-5' /> Run Quick Eval
              </Button>
              <Button size='lg' variant='outline' asChild className='gap-2'>
                <Link to='/incidents'>
                  <AlertTriangle className='h-5 w-5' /> Open Latest Incident
                </Link>
              </Button>
            </div>
          </div>
        </section>

        {/* Section 2: Why It Matters */}
        <section className='py-8'>
          <h2 className='text-2xl font-bold mb-2'>Why it matters</h2>
          <p className='text-sm text-muted-foreground mb-6 max-w-3xl'>
            Production LLM quality degrades silently. Without automated evaluation, no one notices
            until customers complain. This control room closes the loop.
          </p>
          <div className='grid gap-4 md:grid-cols-3'>
            {[
              {
                icon: Zap,
                title: 'Silent LLM Drift',
                body: 'LLM answer quality drifts without warning. No automated eval = no operations. We score every run against a golden dataset and flag regressions.',
              },
              {
                icon: Lock,
                title: 'Local Inference',
                body: 'Ollama + Qwen runs on a local CPU. Lower cost, and private data never leaves the network. DeepSeek is used only as a judge, not for customer replies.',
              },
              {
                icon: UserCheck,
                title: 'Human-Approved Incidents',
                body: 'Drift auto-creates an incident with an LLM-generated summary. A human approves the maintenance plan before execution. Audit log feeds the compliance export.',
              },
            ].map(({ icon: Icon, title, body }) => (
              <Card key={title}>
                <CardHeader className='pb-2'>
                  <div className='flex h-8 w-8 items-center justify-center rounded-md bg-primary/10 text-primary mb-2'>
                    <Icon className='h-4 w-4' />
                  </div>
                  <CardTitle className='text-base'>{title}</CardTitle>
                </CardHeader>
                <CardContent>
                  <p className='text-sm text-muted-foreground leading-relaxed'>{body}</p>
                </CardContent>
              </Card>
            ))}
          </div>
          <div className='mt-6 hidden md:block'>
            <DiagramCard diagram={DIAGRAMS.product} />
          </div>
        </section>

        {/* Section 3: System Architecture */}
        <section className='py-8'>
          <h2 className='text-2xl font-bold mb-2'>System architecture</h2>
          <p className='text-sm text-muted-foreground mb-6 max-w-3xl'>
            React 19 (Vite + TanStack Router) talks to a FastAPI backend over JWT-authenticated REST.
            The backend orchestrates Ollama (local inference), DeepEval + DeepSeek (judge), APScheduler
            (recurring evals), and Langfuse (tracing with PII masking). SQLite is the single source of truth.
          </p>
          <DiagramCard diagram={DIAGRAMS.system} />
        </section>

        {/* Section 3b: Data Model */}
        <section className='py-8'>
          <h2 className='text-2xl font-bold mb-2'>Data model</h2>
          <p className='text-sm text-muted-foreground mb-6 max-w-3xl'>
            Eight SQLite tables, one source of truth. <code>services</code> is the hub: every incident,
            metric, and eval run hangs off a service. <code>eval_runs</code> → <code>eval_question_results</code> tracks
            per-question judge scores so Quick Eval progress streams live. <code>audit_log</code> captures every write for compliance export.
          </p>
          <DiagramCard diagram={DIAGRAMS.schema} />
        </section>

        {/* Section 4: Evaluation Pipeline */}
        <section className='py-8'>
          <h2 className='text-2xl font-bold mb-2'>Evaluation pipeline</h2>
          <p className='text-sm text-muted-foreground mb-6 max-w-3xl'>
            Six steps from a click to a drift verdict. Three judges run in parallel via DeepEval's async
            runner (10 concurrent), so a Quick Eval (7 Q&A) finishes in ~15–30s and a Full Eval (36 Q&A)
            in ~60–90s.
          </p>
          <DiagramCard diagram={DIAGRAMS.eval} />
          <ol className='mt-6 grid gap-3 md:grid-cols-3'>
            {EVAL_STEPS.map((s) => (
              <li key={s.n} className='flex gap-3 rounded-md border bg-card p-3'>
                <span className='flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground text-xs font-bold tabular-nums'>
                  {s.n}
                </span>
                <div>
                  <div className='text-sm font-semibold'>{s.label}</div>
                  <div className='text-xs text-muted-foreground'>{s.sub}</div>
                </div>
              </li>
            ))}
          </ol>
        </section>

        {/* Section 5: Business Flow */}
        <section className='py-8'>
          <h2 className='text-2xl font-bold mb-2'>Business flow</h2>
          <p className='text-sm text-muted-foreground mb-6 max-w-3xl'>
            Click any step to jump into that module. The full loop is: register a service, run eval on it,
            detect drift, triage the incident, then approve and export evidence.
          </p>
          <BusinessFlow />
        </section>

        {/* Section 6: Demo CTA */}
        <section className='py-10 mb-10'>
          <Card className='bg-primary/5 border-primary/30'>
            <CardContent className='flex flex-col md:flex-row md:items-center md:justify-between gap-4 py-8'>
              <div>
                <h3 className='text-xl font-bold'>See it run live</h3>
                <p className='text-sm text-muted-foreground mt-1'>
                  Kicks off a Quick Eval (7 pre-cached Q&A). Expected completion ≤ 30s.
                </p>
              </div>
              <Button size='lg' onClick={runQuickEval} className='gap-2 animate-pulse'>
                <PlayCircle className='h-5 w-5' /> Run Quick Eval
              </Button>
            </CardContent>
          </Card>
        </section>
      </Main>
    </>
  )
}
