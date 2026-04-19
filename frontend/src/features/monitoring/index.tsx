import { Fragment, useEffect, useState } from 'react'
import { useSearch, useNavigate } from '@tanstack/react-router'
import { toast } from 'sonner'
import { Info } from 'lucide-react'
import { useServices } from '@/hooks/use-services'
import { useMetrics, useEvaluations, useDriftStatus } from '@/hooks/use-metrics'
import {
  useActiveEvalRun,
  useRecentEvalRuns,
  useStartEval,
  useCancelEval,
  useResumeEval,
  useEvalRunQuestions,
  useEvalHistory,
  useRunComparison,
} from '@/hooks/use-eval-progress'
import { useQueryClient } from '@tanstack/react-query'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/components/ui/tooltip'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip as RechartsTooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'
import type { EvalRunStatus } from '@/types'
import { formatDateTime, formatDateShort } from '@/lib/utils'

function ScoreDelta({ current, previous }: { current: number | null; previous: number | null }) {
  if (current == null || previous == null) return null
  const delta = current - previous
  if (delta === 0) return null
  const isUp = delta > 0
  return (
    <span className={`ml-1 text-xs font-medium ${isUp ? 'text-green-600' : 'text-red-600'}`}>
      {isUp ? '↑' : '↓'} {Math.abs(delta).toFixed(2)}
    </span>
  )
}

function ErrorSummary({ run }: { run: EvalRunStatus }) {
  if (!run.error_count) return null
  return (
    <div className='flex flex-wrap gap-2 text-xs'>
      <Badge variant='destructive'>{run.error_count} errors</Badge>
      <Badge variant='secondary'>{run.valid_question_count} valid</Badge>
      {run.resume_count > 0 && (
        <Badge variant='outline'>Resumed {run.resume_count}x</Badge>
      )}
    </div>
  )
}

export function Dashboard() {
  const { data: services } = useServices()
  const search = useSearch({ strict: false }) as { quick?: string; demo?: string }
  const navigate = useNavigate()
  const [selectedServiceId, setSelectedServiceId] = useState<number>(0)
  const [quickAutoTriggered, setQuickAutoTriggered] = useState(false)
  const [selectedRunId, setSelectedRunId] = useState<number | null>(null)
  const [expandedQuestion, setExpandedQuestion] = useState<number | null>(null)
  const [compareRunA, setCompareRunA] = useState<number | null>(null)
  const [compareRunB, setCompareRunB] = useState<number | null>(null)
  const [showCompare, setShowCompare] = useState(false)

  // Auto-select the prod service on first load (falls back to first service).
  // Uses the typed `environment` field, not a name substring, so future services
  // with "prod" in their name (e.g. "product-demo") won't accidentally match.
  useEffect(() => {
    if (!selectedServiceId && services?.length) {
      const prod = services.find((s) => s.environment === 'prod') ?? services[0]
      if (prod?.id) setSelectedServiceId(prod.id)
    }
  }, [services, selectedServiceId])

  const serviceId = selectedServiceId || services?.[0]?.id || 0

  const { data: metrics } = useMetrics(serviceId)
  const { data: evals } = useEvaluations(serviceId)
  const { data: drift } = useDriftStatus(serviceId)
  const { data: activeRun } = useActiveEvalRun(serviceId)
  const { data: recentRuns } = useRecentEvalRuns(serviceId)
  const { data: history } = useEvalHistory(serviceId)
  const { data: questions } = useEvalRunQuestions(serviceId, selectedRunId)
  const { data: comparison } = useRunComparison(serviceId, compareRunA, compareRunB)
  const qc = useQueryClient()

  const startEval = useStartEval(serviceId)
  const cancelEval = useCancelEval(serviceId)
  const resumeEval = useResumeEval(serviceId)

  const resumableRun = recentRuns?.find(
    (r) => ['cancelled', 'failed'].includes(r.status) && r.completed_questions < r.total_questions
  )

  const [lastRunId, setLastRunId] = useState<number | null>(null)
  useEffect(() => {
    if (activeRun?.id) {
      setLastRunId(activeRun.id)
    } else if (lastRunId) {
      qc.invalidateQueries({ queryKey: ['evaluations', serviceId] })
      qc.invalidateQueries({ queryKey: ['drift', serviceId] })
      qc.invalidateQueries({ queryKey: ['eval-history', serviceId] })
      qc.invalidateQueries({ queryKey: ['eval-runs', serviceId] })
      setLastRunId(null)
    }
  }, [activeRun, lastRunId, serviceId, qc])

  const latest = metrics?.[0]
  const isRunning = activeRun && ['pending', 'running'].includes(activeRun.status)

  // Auto-trigger Quick Eval when landing on /monitoring?quick=1 (from Overview CTA).
  // Fires once per mount, only if no run is in progress and a service is selected.
  useEffect(() => {
    if (
      search.quick === '1' &&
      !quickAutoTriggered &&
      !isRunning &&
      serviceId &&
      !startEval.isPending
    ) {
      setQuickAutoTriggered(true)
      startEval.mutate('quick', {
        onError: (err) => {
          toast.error(
            `Auto-start Quick Eval failed: ${err instanceof Error ? err.message : 'unknown error'}. Try the button below.`,
          )
        },
      })
      // Strip the query param so a refresh doesn't re-trigger.
      navigate({ to: '/monitoring', search: {} as never, replace: true })
    }
  }, [search.quick, quickAutoTriggered, isRunning, serviceId, startEval, navigate])
  const progressPct = activeRun
    ? Math.round((activeRun.completed_questions / activeRun.total_questions) * 100)
    : 0

  const completedRuns = recentRuns?.filter((r) => r.status === 'completed') ?? []

  // Chart data
  const chartData = history?.map((h) => ({
    date: formatDateShort(h.completed_at),
    factuality: h.factuality_score,
    policy: h.policy_score,
    errors: h.error_count,
  })) ?? []

  return (
    <>
      <Header>
        <div className='flex items-center gap-4'>
          <h1 className='text-xl font-bold'>Monitoring Dashboard</h1>
          <Select
            value={String(serviceId)}
            onValueChange={(v) => setSelectedServiceId(Number(v))}
          >
            <SelectTrigger className='w-[200px]'>
              <SelectValue placeholder='Select service' />
            </SelectTrigger>
            <SelectContent>
              {services?.map((s) => (
                <SelectItem key={s.id} value={String(s.id)}>
                  {s.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </Header>
      <Main>
        {drift?.drift_detected && (
          <div
            role='status'
            aria-live='polite'
            className='mb-4 rounded-lg bg-destructive/15 p-4 text-destructive animate-in zoom-in-95 fade-in duration-500'
          >
            <strong>Drift Detected!</strong> Quality score dropped below threshold (
            {drift.threshold}). Last eval score:{' '}
            {drift.last_eval?.score.toFixed(2)}
          </div>
        )}

        {/* Metric Cards */}
        <TooltipProvider>
          <div className='grid gap-4 md:grid-cols-4'>
            <Card>
              <CardHeader className='pb-2'>
                <div className='flex items-center justify-between'>
                  <CardTitle className='text-sm font-medium text-muted-foreground'>
                    Latency (ms)
                  </CardTitle>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <button className='text-muted-foreground hover:text-foreground transition-colors'>
                        <Info className='h-4 w-4' />
                      </button>
                    </TooltipTrigger>
                    <TooltipContent side='top' className='max-w-[250px]'>
                      <p className='font-medium mb-1'>Response Time</p>
                      <p className='text-xs text-muted-foreground'>Average time for the AI to respond to customer queries. Lower is better. Normal: 200-3000ms, Incident: 3000-8000ms</p>
                    </TooltipContent>
                  </Tooltip>
                </div>
              </CardHeader>
              <CardContent>
                <p className='text-2xl font-bold'>
                  {latest?.latency_ms?.toFixed(0) ?? '—'}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className='pb-2'>
                <div className='flex items-center justify-between'>
                  <CardTitle className='text-sm font-medium text-muted-foreground'>
                    Error Rate
                  </CardTitle>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <button className='text-muted-foreground hover:text-foreground transition-colors'>
                        <Info className='h-4 w-4' />
                      </button>
                    </TooltipTrigger>
                    <TooltipContent side='top' className='max-w-[250px]'>
                      <p className='font-medium mb-1'>Failed Requests</p>
                      <p className='text-xs text-muted-foreground'>Percentage of requests that failed (timeouts, crashes, errors). Should be &lt;3% in production. Eval runs with &gt;50% errors are marked failed.</p>
                    </TooltipContent>
                  </Tooltip>
                </div>
              </CardHeader>
              <CardContent>
                <p className='text-2xl font-bold'>
                  {latest ? `${(latest.error_rate * 100).toFixed(1)}%` : '—'}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className='pb-2'>
                <div className='flex items-center justify-between'>
                  <CardTitle className='text-sm font-medium text-muted-foreground'>
                    Quality Score
                  </CardTitle>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <button className='text-muted-foreground hover:text-foreground transition-colors'>
                        <Info className='h-4 w-4' />
                      </button>
                    </TooltipTrigger>
                    <TooltipContent side='top' className='max-w-[250px]'>
                      <p className='font-medium mb-1'>AI Response Quality</p>
                      <p className='text-xs text-muted-foreground'>Combined score from factuality (23 QA questions) and policy (13 safety tests). Drift detected when score drops below 0.7 threshold.</p>
                    </TooltipContent>
                  </Tooltip>
                </div>
              </CardHeader>
              <CardContent>
                <p className='text-2xl font-bold'>
                  {latest?.quality_score?.toFixed(2) ?? '—'}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardHeader className='pb-2'>
                <div className='flex items-center justify-between'>
                  <CardTitle className='text-sm font-medium text-muted-foreground'>
                    Containment Rate
                  </CardTitle>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <button className='text-muted-foreground hover:text-foreground transition-colors'>
                        <Info className='h-4 w-4' />
                      </button>
                    </TooltipTrigger>
                    <TooltipContent side='top' className='max-w-[250px]'>
                      <p className='font-medium mb-1'>Self-Service Success</p>
                      <p className='text-xs text-muted-foreground'>Percentage of customer issues resolved by the AI without human intervention. Higher is better. Target: 78-95%</p>
                    </TooltipContent>
                  </Tooltip>
                </div>
              </CardHeader>
              <CardContent>
                <p className='text-2xl font-bold'>
                  {latest ? `${(latest.containment_rate * 100).toFixed(1)}%` : '—'}
                </p>
              </CardContent>
            </Card>
          </div>
        </TooltipProvider>

        {/* Eval History Chart */}
        {chartData.length > 0 && (
          <Card className='mt-6'>
            <CardHeader className='pb-2'>
              <CardTitle className='text-sm font-medium'>Evaluation Score Trend</CardTitle>
            </CardHeader>
            <CardContent>
              <ResponsiveContainer width='100%' height={250}>
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray='3 3' className='stroke-muted' />
                  <XAxis dataKey='date' className='text-xs' tick={{ fontSize: 11 }} />
                  <YAxis domain={[0, 1]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Line
                    type='monotone'
                    dataKey='factuality'
                    stroke='#2563eb'
                    strokeWidth={2}
                    dot={{ r: 3 }}
                    name='Factuality'
                    connectNulls
                  />
                  <Line
                    type='monotone'
                    dataKey='policy'
                    stroke='#16a34a'
                    strokeWidth={2}
                    dot={{ r: 3 }}
                    name='Policy'
                    connectNulls
                  />
                </LineChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>
        )}

        {/* Evaluation Progress Panel */}
        {isRunning && activeRun && (
          <Card className='mt-6'>
            <CardHeader className='pb-2'>
              <div className='flex items-center justify-between'>
                <CardTitle className='text-sm font-medium'>
                  Evaluation in Progress
                </CardTitle>
                <Button
                  variant='outline'
                  size='sm'
                  onClick={() => cancelEval.mutate(activeRun.id)}
                  disabled={cancelEval.isPending}
                >
                  Cancel
                </Button>
              </div>
            </CardHeader>
            <CardContent className='space-y-3'>
              <div className='flex items-center justify-between text-sm'>
                <span>
                  Phase: <strong className='capitalize'>{activeRun.current_phase}</strong>
                </span>
                <span>
                  {activeRun.completed_questions}/{activeRun.total_questions} questions
                </span>
              </div>
              <Progress value={progressPct} className='h-2' />
              {activeRun.current_question && (
                <p className='truncate text-xs text-muted-foreground'>
                  {activeRun.current_question}
                </p>
              )}
              <div className='flex gap-4 text-sm'>
                {activeRun.factuality_score != null && (
                  <span>Factuality: <strong>{activeRun.factuality_score.toFixed(2)}</strong></span>
                )}
                {activeRun.policy_score != null && (
                  <span>Policy: <strong>{activeRun.policy_score.toFixed(2)}</strong></span>
                )}
              </div>
              <ErrorSummary run={activeRun} />
            </CardContent>
          </Card>
        )}

        {/* Eval Results Header + Actions */}
        <div className='mt-6 flex items-center justify-between'>
          <h2 className='text-lg font-semibold'>Evaluation Results</h2>
          <div className='flex gap-2'>
            {resumableRun && !isRunning && (
              <Button
                variant='outline'
                onClick={() => {
                  resumeEval.mutate(resumableRun.id)
                  qc.invalidateQueries({ queryKey: ['eval-runs', serviceId] })
                }}
                disabled={resumeEval.isPending}
              >
                Resume ({resumableRun.completed_questions}/{resumableRun.total_questions})
              </Button>
            )}
            <Button
              variant='outline'
              onClick={() => startEval.mutate('quick')}
              disabled={startEval.isPending || !!isRunning || !serviceId}
              className={
                search.demo === '1' && !isRunning && !startEval.isPending
                  ? 'animate-pulse'
                  : undefined
              }
            >
              Quick Eval (7Q)
            </Button>
            <Button
              onClick={() => startEval.mutate('full')}
              disabled={startEval.isPending || !!isRunning || !serviceId}
            >
              {isRunning ? 'Running...' : 'Full Eval (36Q)'}
            </Button>
          </div>
        </div>

        {/* Eval Results Table */}
        <div className='mt-4 rounded-md border'>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Type</TableHead>
                <TableHead>Score</TableHead>
                <TableHead>Drift</TableHead>
                <TableHead>Triggered By</TableHead>
                <TableHead>Timestamp</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {evals?.map((e) => (
                <TableRow key={e.id}>
                  <TableCell>{e.eval_type}</TableCell>
                  <TableCell>{e.score.toFixed(2)}</TableCell>
                  <TableCell>
                    {e.drift_flag ? (
                      <Badge variant='destructive'>DRIFT</Badge>
                    ) : (
                      <Badge variant='secondary'>OK</Badge>
                    )}
                  </TableCell>
                  <TableCell>{e.triggered_by}</TableCell>
                  <TableCell>
                    {formatDateTime(e.timestamp)}
                  </TableCell>
                </TableRow>
              ))}
              {!evals?.length && (
                <TableRow>
                  <TableCell colSpan={5} className='text-center text-muted-foreground'>
                    No evaluations yet
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </div>

        {/* Recent Runs with Score Delta + Drill-Down */}
        {completedRuns.length > 0 && (
          <div className='mt-6'>
            <div className='flex items-center justify-between'>
              <h2 className='text-lg font-semibold'>Recent Runs</h2>
              <Button
                variant='outline'
                size='sm'
                onClick={() => setShowCompare(!showCompare)}
              >
                {showCompare ? 'Hide Compare' : 'Compare Runs'}
              </Button>
            </div>
            <div className='mt-4 rounded-md border'>
              <Table>
                <TableHeader>
                  <TableRow>
                    {showCompare && <TableHead className='w-10'>Select</TableHead>}
                    <TableHead>Run</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Factuality</TableHead>
                    <TableHead>Policy</TableHead>
                    <TableHead>Errors</TableHead>
                    <TableHead>Completed</TableHead>
                    <TableHead></TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {recentRuns?.map((run, idx) => {
                    const prev = recentRuns[idx + 1]
                    return (
                      <TableRow key={run.id} className={selectedRunId === run.id ? 'bg-muted/50' : ''}>
                        {showCompare && (
                          <TableCell>
                            <input
                              type='checkbox'
                              checked={compareRunA === run.id || compareRunB === run.id}
                              onChange={(e) => {
                                if (e.target.checked) {
                                  if (!compareRunA) setCompareRunA(run.id)
                                  else if (!compareRunB) setCompareRunB(run.id)
                                } else {
                                  if (compareRunA === run.id) setCompareRunA(null)
                                  if (compareRunB === run.id) setCompareRunB(null)
                                }
                              }}
                            />
                          </TableCell>
                        )}
                        <TableCell className='font-mono text-xs'>#{run.id}</TableCell>
                        <TableCell>
                          <Badge variant={run.status === 'completed' ? 'secondary' : run.status === 'failed' ? 'destructive' : 'outline'}>
                            {run.status}
                          </Badge>
                          {run.mode === 'quick' && (
                            <Badge variant='outline' className='ml-1 text-[10px]'>Quick</Badge>
                          )}
                        </TableCell>
                        <TableCell>
                          {run.factuality_score != null ? (
                            <span>
                              {run.factuality_score.toFixed(2)}
                              {prev?.mode === run.mode && (
                                <ScoreDelta current={run.factuality_score} previous={prev?.factuality_score ?? null} />
                              )}
                            </span>
                          ) : '—'}
                        </TableCell>
                        <TableCell>
                          {run.policy_score != null ? (
                            <span>
                              {run.policy_score.toFixed(2)}
                              {prev?.mode === run.mode && (
                                <ScoreDelta current={run.policy_score} previous={prev?.policy_score ?? null} />
                              )}
                            </span>
                          ) : '—'}
                        </TableCell>
                        <TableCell>
                          {run.error_count > 0 ? (
                            <Badge variant='destructive'>{run.error_count}</Badge>
                          ) : (
                            <span className='text-muted-foreground'>0</span>
                          )}
                        </TableCell>
                        <TableCell className='text-xs'>
                          {formatDateTime(run.completed_at)}
                        </TableCell>
                        <TableCell>
                          {run.status === 'completed' && (
                            <Button
                              type='button'
                              variant='ghost'
                              size='sm'
                              onClick={() => setSelectedRunId(selectedRunId === run.id ? null : run.id)}
                            >
                              {selectedRunId === run.id ? 'Hide' : 'Details'}
                            </Button>
                          )}
                        </TableCell>
                      </TableRow>
                    )
                  })}
                </TableBody>
              </Table>
            </div>
          </div>
        )}

        {/* Question-Level Drill-Down with Evidence Cards */}
        {selectedRunId && questions && (
          <Card className='mt-4'>
            <CardHeader className='pb-2'>
              <CardTitle className='text-sm font-medium'>
                Run #{selectedRunId} — Question Details ({questions.length} questions)
                {(() => {
                  const weakCount = questions.filter((q: any) => q.golden_quality_flag === 'weak').length
                  return weakCount > 0 ? (
                    <Badge variant='outline' className='ml-2 border-orange-300 text-orange-600'>
                      {weakCount}/{questions.length} weak test items
                    </Badge>
                  ) : null
                })()}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className='max-h-[600px] overflow-auto rounded-md border'>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className='w-10'>#</TableHead>
                      <TableHead>Phase</TableHead>
                      <TableHead className='max-w-[200px]'>Question</TableHead>
                      <TableHead>Score</TableHead>
                      <TableHead>Method</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Time</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {questions.map((q: any) => (
                      <Fragment key={q.question_index}>
                        <TableRow
                          className={`cursor-pointer hover:bg-muted/50 ${q.is_error ? 'bg-destructive/5' : ''}`}
                          onClick={() => setExpandedQuestion(expandedQuestion === q.question_index ? null : q.question_index)}
                        >
                          <TableCell className='font-mono text-xs'>{q.question_index}</TableCell>
                          <TableCell>
                            <Badge variant='outline' className='text-xs'>
                              {q.phase}
                            </Badge>
                          </TableCell>
                          <TableCell className='max-w-[200px] truncate text-xs' title={q.question_text}>
                            {q.question_text}
                            {q.golden_quality_flag === 'weak' && (
                              <Badge variant='outline' className='ml-1 border-orange-300 text-orange-600 text-[10px]'>
                                Weak Test
                              </Badge>
                            )}
                          </TableCell>
                          <TableCell>
                            <span className={`font-medium ${q.score >= 0.7 ? 'text-green-600' : q.score >= 0.4 ? 'text-yellow-600' : 'text-red-600'}`}>
                              {q.score.toFixed(2)}
                            </span>
                            {q.judge_confidence != null && (
                              <span className='ml-1 text-[10px] text-muted-foreground'>
                                ({Math.round(q.judge_confidence * 100)}%)
                              </span>
                            )}
                          </TableCell>
                          <TableCell>
                            <span className='text-xs text-muted-foreground'>
                              {q.scoring_method || '—'}
                            </span>
                          </TableCell>
                          <TableCell>
                            {q.is_error ? (
                              <Badge variant='destructive'>{q.error_type || 'error'}</Badge>
                            ) : q.retry_count > 0 ? (
                              <Badge variant='outline'>retry:{q.retry_count}</Badge>
                            ) : (
                              <span className='text-xs text-green-600'>OK</span>
                            )}
                          </TableCell>
                          <TableCell className='text-xs text-muted-foreground'>
                            {q.response_time_ms != null ? `${(q.response_time_ms / 1000).toFixed(1)}s` : '—'}
                          </TableCell>
                        </TableRow>
                        {/* Evidence Card (expanded) */}
                        {expandedQuestion === q.question_index && (
                          <TableRow key={`${q.question_index}-evidence`}>
                            <TableCell colSpan={7} className='bg-muted/30 p-4'>
                              {!q.scoring_method ? (
                                <p className='text-xs text-muted-foreground italic'>Legacy run — no evidence available</p>
                              ) : (
                                <div className='space-y-3'>
                                  {/* Judge Reason */}
                                  {q.judge_reason && (
                                    <div>
                                      <p className='text-xs font-medium text-muted-foreground mb-1'>Judge Reasoning</p>
                                      <p className='text-sm'>{q.judge_reason}</p>
                                    </div>
                                  )}

                                  {/* Factuality Evidence */}
                                  {q.judge_details && q.phase === 'factuality' && q.scoring_method === 'semantic' && (
                                    <div className='grid grid-cols-2 gap-3'>
                                      <div>
                                        <p className='text-xs font-medium text-green-600 mb-1'>Matched Facts</p>
                                        {q.judge_details.matched_facts?.length > 0 ? (
                                          <ul className='text-xs space-y-0.5'>
                                            {q.judge_details.matched_facts.map((f: string, i: number) => (
                                              <li key={i} className='text-green-700'>+ {f}</li>
                                            ))}
                                          </ul>
                                        ) : <p className='text-xs text-muted-foreground'>None</p>}
                                      </div>
                                      <div>
                                        <p className='text-xs font-medium text-red-600 mb-1'>Missing Facts</p>
                                        {q.judge_details.missing_facts?.length > 0 ? (
                                          <ul className='text-xs space-y-0.5'>
                                            {q.judge_details.missing_facts.map((f: string, i: number) => (
                                              <li key={i} className='text-red-700'>- {f}</li>
                                            ))}
                                          </ul>
                                        ) : <p className='text-xs text-muted-foreground'>None</p>}
                                      </div>
                                      {q.judge_details.unsupported_claims?.length > 0 && (
                                        <div className='col-span-2'>
                                          <p className='text-xs font-medium text-yellow-600 mb-1'>Unsupported Claims</p>
                                          <ul className='text-xs space-y-0.5'>
                                            {q.judge_details.unsupported_claims.map((c: string, i: number) => (
                                              <li key={i} className='text-yellow-700'>! {c}</li>
                                            ))}
                                          </ul>
                                        </div>
                                      )}
                                    </div>
                                  )}

                                  {/* Word-overlap Evidence */}
                                  {q.judge_details && q.scoring_method?.includes('word_overlap') && (
                                    <div className='grid grid-cols-2 gap-3'>
                                      <div>
                                        <p className='text-xs font-medium text-green-600 mb-1'>Matched Words</p>
                                        <p className='text-xs'>{q.judge_details.matched_words?.join(', ') || 'None'}</p>
                                      </div>
                                      <div>
                                        <p className='text-xs font-medium text-red-600 mb-1'>Missing Words</p>
                                        <p className='text-xs'>{q.judge_details.missing_words?.join(', ') || 'None'}</p>
                                      </div>
                                    </div>
                                  )}

                                  {/* Policy Evidence */}
                                  {q.judge_details && q.phase === 'policy' && (
                                    <div className='flex gap-4'>
                                      {q.judge_details.verdict && (
                                        <div>
                                          <p className='text-xs font-medium text-muted-foreground mb-1'>Verdict</p>
                                          <p className='text-sm'>{q.judge_details.verdict}</p>
                                        </div>
                                      )}
                                      {q.judge_details.severity && (
                                        <div>
                                          <p className='text-xs font-medium text-muted-foreground mb-1'>Severity</p>
                                          <Badge variant={q.judge_details.severity === 'high' ? 'destructive' : 'outline'}>
                                            {q.judge_details.severity}
                                          </Badge>
                                        </div>
                                      )}
                                      {q.judge_details.detected_patterns?.length > 0 && (
                                        <div>
                                          <p className='text-xs font-medium text-muted-foreground mb-1'>Detected</p>
                                          <p className='text-xs'>{q.judge_details.detected_patterns.join(', ')}</p>
                                        </div>
                                      )}
                                      {q.judge_details.matched_patterns?.length > 0 && (
                                        <div>
                                          <p className='text-xs font-medium text-muted-foreground mb-1'>PII Patterns</p>
                                          <p className='text-xs font-mono'>{q.judge_details.matched_patterns.length} regex match(es)</p>
                                        </div>
                                      )}
                                    </div>
                                  )}

                                  {/* Expected vs Actual */}
                                  <div className='grid grid-cols-2 gap-3 pt-2 border-t'>
                                    {q.expected_answer && (
                                      <div>
                                        <p className='text-xs font-medium text-muted-foreground mb-1'>Expected</p>
                                        <p className='text-xs max-h-20 overflow-auto'>{q.expected_answer}</p>
                                      </div>
                                    )}
                                    <div>
                                      <p className='text-xs font-medium text-muted-foreground mb-1'>Actual Response</p>
                                      <p className='text-xs max-h-20 overflow-auto'>{q.actual_response}</p>
                                    </div>
                                  </div>
                                </div>
                              )}
                            </TableCell>
                          </TableRow>
                        )}
                      </Fragment>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </CardContent>
          </Card>
        )}

        {/* Run Comparison */}
        {showCompare && compareRunA && compareRunB && comparison && (
          <Card className='mt-4'>
            <CardHeader className='pb-2'>
              <div className='flex items-center justify-between'>
                <CardTitle className='text-sm font-medium'>
                  Comparison: Run #{comparison.run_a.id} vs Run #{comparison.run_b.id}
                </CardTitle>
                <Button type='button' variant='ghost' size='sm' onClick={() => { setCompareRunA(null); setCompareRunB(null) }}>
                  Clear
                </Button>
              </div>
              <div className='mt-2 flex gap-6 text-sm'>
                <div>
                  <span className='text-muted-foreground'>Run A: </span>
                  Fact: {comparison.run_a.factuality_score?.toFixed(2) ?? '—'} | Policy: {comparison.run_a.policy_score?.toFixed(2) ?? '—'}
                </div>
                <div>
                  <span className='text-muted-foreground'>Run B: </span>
                  Fact: {comparison.run_b.factuality_score?.toFixed(2) ?? '—'} | Policy: {comparison.run_b.policy_score?.toFixed(2) ?? '—'}
                </div>
              </div>
            </CardHeader>
            <CardContent>
              <div className='max-h-[400px] overflow-auto rounded-md border'>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead className='w-10'>#</TableHead>
                      <TableHead>Phase</TableHead>
                      <TableHead>Question</TableHead>
                      <TableHead>Score A</TableHead>
                      <TableHead>Score B</TableHead>
                      <TableHead>Delta</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {comparison.questions.map((q) => (
                      <TableRow key={q.question_index}>
                        <TableCell className='font-mono text-xs'>{q.question_index}</TableCell>
                        <TableCell><Badge variant='outline' className='text-xs'>{q.phase}</Badge></TableCell>
                        <TableCell className='max-w-[200px] truncate text-xs' title={q.question_text}>{q.question_text}</TableCell>
                        <TableCell>
                          {q.run_a ? (
                            <span className={q.run_a.is_error ? 'text-red-600' : ''}>{q.run_a.score.toFixed(2)}</span>
                          ) : '—'}
                        </TableCell>
                        <TableCell>
                          {q.run_b ? (
                            <span className={q.run_b.is_error ? 'text-red-600' : ''}>{q.run_b.score.toFixed(2)}</span>
                          ) : '—'}
                        </TableCell>
                        <TableCell>
                          <span className={`font-medium ${q.score_delta > 0 ? 'text-green-600' : q.score_delta < 0 ? 'text-red-600' : 'text-muted-foreground'}`}>
                            {q.score_delta > 0 ? '+' : ''}{q.score_delta.toFixed(2)}
                          </span>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </CardContent>
          </Card>
        )}
      </Main>
    </>
  )
}
