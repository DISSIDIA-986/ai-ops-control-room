import { useEffect, useState } from 'react'
import { useServices } from '@/hooks/use-services'
import { useMetrics, useEvaluations, useDriftStatus } from '@/hooks/use-metrics'
import { useActiveEvalRun, useRecentEvalRuns, useStartEval, useCancelEval, useResumeEval } from '@/hooks/use-eval-progress'
import { useQueryClient } from '@tanstack/react-query'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'

export function Dashboard() {
  const { data: services } = useServices()
  const [selectedServiceId, setSelectedServiceId] = useState<number>(0)

  // Auto-select first service
  const serviceId = selectedServiceId || services?.[0]?.id || 0

  const { data: metrics } = useMetrics(serviceId)
  const { data: evals } = useEvaluations(serviceId)
  const { data: drift } = useDriftStatus(serviceId)
  const { data: activeRun } = useActiveEvalRun(serviceId)
  const { data: recentRuns } = useRecentEvalRuns(serviceId)
  const qc = useQueryClient()

  const startEval = useStartEval(serviceId)
  const cancelEval = useCancelEval(serviceId)
  const resumeEval = useResumeEval(serviceId)

  // Find the most recent cancelled/failed run that can be resumed
  const resumableRun = recentRuns?.find(
    (r) => ['cancelled', 'failed'].includes(r.status) && r.completed_questions < r.total_questions
  )

  // Track the last completed run to detect when a run finishes
  const [lastRunId, setLastRunId] = useState<number | null>(null)
  useEffect(() => {
    if (activeRun?.id) {
      setLastRunId(activeRun.id)
    } else if (lastRunId) {
      // Run just finished — refresh eval results and drift
      qc.invalidateQueries({ queryKey: ['evaluations', serviceId] })
      qc.invalidateQueries({ queryKey: ['drift', serviceId] })
      setLastRunId(null)
    }
  }, [activeRun, lastRunId, serviceId, qc])

  const latest = metrics?.[0]
  const isRunning = activeRun && ['pending', 'running'].includes(activeRun.status)
  const progressPct = activeRun
    ? Math.round((activeRun.completed_questions / activeRun.total_questions) * 100)
    : 0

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
          <div className='mb-4 rounded-lg bg-destructive/15 p-4 text-destructive'>
            <strong>Drift Detected!</strong> Quality score dropped below threshold (
            {drift.threshold}). Last eval score:{' '}
            {drift.last_eval?.score.toFixed(2)}
          </div>
        )}

        <div className='grid gap-4 md:grid-cols-4'>
          <Card>
            <CardHeader className='pb-2'>
              <CardTitle className='text-sm font-medium text-muted-foreground'>
                Latency (ms)
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className='text-2xl font-bold'>
                {latest?.latency_ms?.toFixed(0) ?? '—'}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className='pb-2'>
              <CardTitle className='text-sm font-medium text-muted-foreground'>
                Error Rate
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className='text-2xl font-bold'>
                {latest ? `${(latest.error_rate * 100).toFixed(1)}%` : '—'}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className='pb-2'>
              <CardTitle className='text-sm font-medium text-muted-foreground'>
                Quality Score
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className='text-2xl font-bold'>
                {latest?.quality_score?.toFixed(2) ?? '—'}
              </p>
            </CardContent>
          </Card>
          <Card>
            <CardHeader className='pb-2'>
              <CardTitle className='text-sm font-medium text-muted-foreground'>
                Containment Rate
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className='text-2xl font-bold'>
                {latest ? `${(latest.containment_rate * 100).toFixed(1)}%` : '—'}
              </p>
            </CardContent>
          </Card>
        </div>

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
            </CardContent>
          </Card>
        )}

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
              onClick={() => startEval.mutate()}
              disabled={startEval.isPending || !!isRunning || !serviceId}
            >
              {isRunning ? 'Running...' : 'Run Evaluation'}
            </Button>
          </div>
        </div>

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
                    {new Date(e.timestamp).toLocaleString()}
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
      </Main>
    </>
  )
}
