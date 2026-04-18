import { useState } from 'react'
import {
  useIncidents,
  useIncident,
  useCreateIncident,
  useUpdateIncident,
  useGenerateSummary,
  useApproveSummary,
} from '@/hooks/use-incidents'
import { useServices } from '@/hooks/use-services'
import { useStartEval } from '@/hooks/use-eval-progress'
import { toast } from 'sonner'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Checkbox } from '@/components/ui/checkbox'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { DatePicker } from '@/components/date-picker'
import type { IncidentCreate, Incident } from '@/types'
import { formatDateTime } from '@/lib/utils'

const CHECKLIST_ITEMS = [
  { key: 'data_quality_issue', label: 'Data Quality Issue' },
  { key: 'prompt_or_system_message_changed', label: 'Prompt/System Message Changed' },
  { key: 'model_updated_or_swapped', label: 'Model Updated or Swapped' },
  { key: 'infrastructure_problem', label: 'Infrastructure Problem' },
  { key: 'safety_policy_violation', label: 'Safety Policy Violation' },
  { key: 'knowledge_base_changed', label: 'Knowledge Base Changed' },
  { key: 'upstream_api_failure', label: 'Upstream API Failure' },
]

const severityColors: Record<string, 'default' | 'secondary' | 'destructive' | 'outline'> = {
  critical: 'destructive',
  high: 'destructive',
  medium: 'default',
  low: 'secondary',
}

const statusColors: Record<string, 'default' | 'secondary' | 'destructive' | 'outline'> = {
  open: 'destructive',
  investigating: 'default',
  resolved: 'secondary',
  closed: 'outline',
}

export function Incidents() {
  const { data: incidents, isLoading } = useIncidents()
  const { data: services } = useServices()
  const createIncident = useCreateIncident()
  const updateIncident = useUpdateIncident()
  const generateSummary = useGenerateSummary()
  const approveSummary = useApproveSummary()
  const [createOpen, setCreateOpen] = useState(false)
  const [detailIncidentId, setDetailIncidentId] = useState<number | null>(null)
  const [detailIncident, setDetailIncident] = useState<Incident | null>(null)
  const { data: fetchedIncident } = useIncident(detailIncidentId ?? 0)
  
  // Sync fetched data with local state when it changes
  const displayedIncident = fetchedIncident ?? detailIncident
  const [form, setForm] = useState<IncidentCreate>({
    service_id: 0,
    severity: 'medium',
    title: '',
    symptoms: '',
    timeline: '',
  })
  const startEval = useStartEval(displayedIncident?.service_id ?? 0)
  const [draftSummary, setDraftSummary] = useState<string>('')
  const [draftRootCauses, setDraftRootCauses] = useState<string>('')
  const [planForm, setPlanForm] = useState({
    description: '',
    risk_level: 'medium',
    rollback_plan: '',
    validation_steps: '',
    scheduled_date: '',
    human_approved: false,
  })

  const handleCreate = () => {
    createIncident.mutate(form, {
      onSuccess: () => {
        setCreateOpen(false)
        setForm({ service_id: 0, severity: 'medium', title: '', symptoms: '', timeline: '' })
      },
    })
  }

  const handleGenerate = (id: number) => {
    generateSummary.mutate(id, {
      onSuccess: (data) => {
        const d = data.draft_summary
        setDraftSummary(d.stakeholder_summary || '')
        setDraftRootCauses(Array.isArray(d.root_causes) ? d.root_causes.join(', ') : '')
      },
    })
  }

  const handleApprove = (id: number) => {
    approveSummary.mutate(
      { id, summary: draftSummary, root_causes: draftRootCauses },
      { onSuccess: () => { setDetailIncident(null); setDetailIncidentId(null); } }
    )
  }

  const handleChecklist = (incidentId: number, key: string, checked: boolean) => {
    const currentChecklist = displayedIncident?.checklist_json
      ? JSON.parse(displayedIncident.checklist_json)
      : {}
    const updated = { ...currentChecklist, [key]: checked }

    // Optimistic update: update local state immediately for responsive UI
    if (displayedIncident) {
      setDetailIncident({
        ...displayedIncident,
        checklist_json: JSON.stringify(updated),
      })
    }

    updateIncident.mutate({ id: incidentId, data: { checklist_json: updated } })
  }

  const handleStatusChange = (incidentId: number, status: string) => {
    updateIncident.mutate({ id: incidentId, data: { status } })
  }

  const initPlanForm = (incident: Incident) => {
    if (incident.maintenance_plan_json) {
      const plan = JSON.parse(incident.maintenance_plan_json)
      setPlanForm({
        description: plan.description || '',
        risk_level: plan.risk_level || 'medium',
        rollback_plan: plan.rollback_plan || '',
        validation_steps: Array.isArray(plan.validation_steps)
          ? plan.validation_steps.join('\n')
          : '',
        scheduled_date: plan.scheduled_date || '',
        human_approved: plan.human_approved || false,
      })
    } else {
      setPlanForm({
        description: '',
        risk_level: 'medium',
        rollback_plan: '',
        validation_steps: '',
        scheduled_date: '',
        human_approved: false,
      })
    }
  }

  const handleSavePlan = (incidentId: number) => {
    const planData = {
      description: planForm.description,
      risk_level: planForm.risk_level,
      rollback_plan: planForm.rollback_plan,
      validation_steps: planForm.validation_steps
        .split('\n')
        .map((s) => s.trim())
        .filter((s) => s.length > 0),
      scheduled_date: planForm.scheduled_date,
      human_approved: planForm.human_approved,
    }

    if (displayedIncident) {
      setDetailIncident({
        ...displayedIncident,
        maintenance_plan_json: JSON.stringify(planData),
      })
    }

    updateIncident.mutate({ id: incidentId, data: { maintenance_plan_json: planData } })
  }

  return (
    <>
      <Header>
        <div className='flex items-center justify-between w-full'>
          <h1 className='text-xl font-bold'>Incident Triage</h1>
          <Dialog open={createOpen} onOpenChange={setCreateOpen}>
            <DialogTrigger asChild>
              <Button>Create Incident</Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>New Incident</DialogTitle>
              </DialogHeader>
              <div className='grid gap-4 py-4'>
                <div className='grid gap-2'>
                  <Label>Service</Label>
                  <Select onValueChange={(v) => setForm({ ...form, service_id: Number(v) })}>
                    <SelectTrigger><SelectValue placeholder='Select service' /></SelectTrigger>
                    <SelectContent>
                      {services?.map((s) => (
                        <SelectItem key={s.id} value={String(s.id)}>{s.name}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className='grid gap-2'>
                  <Label>Severity</Label>
                  <Select value={form.severity} onValueChange={(v) => setForm({ ...form, severity: v })}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value='critical'>Critical</SelectItem>
                      <SelectItem value='high'>High</SelectItem>
                      <SelectItem value='medium'>Medium</SelectItem>
                      <SelectItem value='low'>Low</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className='grid gap-2'>
                  <Label>Title</Label>
                  <Input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
                </div>
                <div className='grid gap-2'>
                  <Label>Symptoms</Label>
                  <Textarea value={form.symptoms} onChange={(e) => setForm({ ...form, symptoms: e.target.value })} />
                </div>
                <div className='grid gap-2'>
                  <Label>Timeline</Label>
                  <Textarea
                    value={form.timeline || ''}
                    onChange={(e) => setForm({ ...form, timeline: e.target.value })}
                    placeholder={'Describe the sequence of events, e.g.\n3:00 PM - User reports slow responses\n3:15 PM - Error rate spike detected'}
                  />
                </div>
                <Button onClick={handleCreate} disabled={createIncident.isPending}>
                  {createIncident.isPending ? 'Creating...' : 'Create Incident'}
                </Button>
              </div>
            </DialogContent>
          </Dialog>
        </div>
      </Header>
      <Main>
        {displayedIncident ? (
          <div className='space-y-6'>
            <div className='flex items-center justify-between'>
              <div>
                <h2 className='text-lg font-semibold'>{displayedIncident.title}</h2>
                <p className='text-sm text-muted-foreground'>{displayedIncident.symptoms}</p>
                {displayedIncident.timeline && (
                  <div className='mt-2'>
                    <span className='text-xs font-medium text-muted-foreground'>Timeline</span>
                    <p className='text-sm whitespace-pre-line'>{displayedIncident.timeline}</p>
                  </div>
                )}
              </div>
              <div className='flex gap-2 items-center'>
                <Select
                  value={displayedIncident.status}
                  onValueChange={(v) => handleStatusChange(displayedIncident.id, v)}
                >
                  <SelectTrigger className='w-[160px]'>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value='open'>Open</SelectItem>
                    <SelectItem value='investigating'>Investigating</SelectItem>
                    <SelectItem value='resolved'>Resolved</SelectItem>
                    <SelectItem value='closed'>Closed</SelectItem>
                  </SelectContent>
                </Select>
                <Button variant='outline' onClick={() => { setDetailIncident(null); setDetailIncidentId(null); }}>Back</Button>
              </div>
            </div>

            <Card>
              <CardHeader><CardTitle>Troubleshooting Checklist</CardTitle></CardHeader>
              <CardContent>
                <div className='space-y-3'>
                  {CHECKLIST_ITEMS.map(({ key, label }) => {
                    const checklist = displayedIncident.checklist_json
                      ? JSON.parse(displayedIncident.checklist_json)
                      : {}
                    return (
                      <div key={key} className='flex items-center gap-2'>
                        <Checkbox
                          checked={checklist[key] || false}
                          onCheckedChange={(checked) =>
                            handleChecklist(displayedIncident.id, key, !!checked)
                          }
                        />
                        <Label>{label}</Label>
                      </div>
                    )
                  })}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className='flex items-center justify-between'>
                  <CardTitle>LLM Summary</CardTitle>
                  {!displayedIncident.human_approved && (
                    <button
                      type='button'
                      className='inline-flex items-center justify-center rounded-md border bg-background px-4 py-2 text-sm font-medium shadow-sm hover:bg-accent hover:text-accent-foreground disabled:pointer-events-none disabled:opacity-50'
                      onClick={(e) => {
                        e.preventDefault()
                        e.stopPropagation()
                        handleGenerate(displayedIncident.id)
                      }}
                      disabled={generateSummary.isPending}
                    >
                      {generateSummary.isPending ? 'Generating...' : 'Generate Summary'}
                    </button>
                  )}
                </div>
              </CardHeader>
              <CardContent>
                {displayedIncident.human_approved ? (
                  <div className='space-y-2'>
                    <Badge variant='secondary'>Approved</Badge>
                    <p>{displayedIncident.llm_summary}</p>
                    <p className='text-sm text-muted-foreground'>
                      Root causes: {displayedIncident.llm_root_cause}
                    </p>
                  </div>
                ) : (
                  <div className='space-y-4'>
                    <div className='grid gap-2'>
                      <Label>Stakeholder Summary</Label>
                      <Textarea
                        value={draftSummary}
                        onChange={(e) => setDraftSummary(e.target.value)}
                        placeholder='Generate or write summary...'
                      />
                    </div>
                    <div className='grid gap-2'>
                      <Label>Root Causes</Label>
                      <Input
                        value={draftRootCauses}
                        onChange={(e) => setDraftRootCauses(e.target.value)}
                        placeholder='Comma-separated root causes'
                      />
                    </div>
                    <Button
                      onClick={() => handleApprove(displayedIncident.id)}
                      disabled={!draftSummary || approveSummary.isPending}
                    >
                      {approveSummary.isPending ? 'Approving...' : 'Approve Summary'}
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className='flex items-center justify-between'>
                  <CardTitle>Maintenance Plan</CardTitle>
                  {displayedIncident.maintenance_plan_json && (() => {
                    const plan = JSON.parse(displayedIncident.maintenance_plan_json)
                    return plan.human_approved ? (
                      <Badge className='bg-green-600'>Approved</Badge>
                    ) : (
                      <Badge variant='default'>Draft</Badge>
                    )
                  })()}
                </div>
              </CardHeader>
              <CardContent>
                <div className='space-y-4'>
                  <div className='grid gap-2'>
                    <Label>Description</Label>
                    <Input
                      value={planForm.description}
                      onChange={(e) => setPlanForm({ ...planForm, description: e.target.value })}
                      placeholder='Brief description of the maintenance plan'
                    />
                  </div>
                  <div className='grid gap-2'>
                    <Label>Risk Level</Label>
                    <Select
                      value={planForm.risk_level}
                      onValueChange={(v) => setPlanForm({ ...planForm, risk_level: v })}
                    >
                      <SelectTrigger><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value='low'>Low</SelectItem>
                        <SelectItem value='medium'>Medium</SelectItem>
                        <SelectItem value='high'>High</SelectItem>
                        <SelectItem value='critical'>Critical</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div className='grid gap-2'>
                    <Label>Rollback Plan</Label>
                    <Textarea
                      value={planForm.rollback_plan}
                      onChange={(e) => setPlanForm({ ...planForm, rollback_plan: e.target.value })}
                      placeholder='Steps to revert if the update fails...'
                    />
                  </div>
                  <div className='grid gap-2'>
                    <Label>Validation Steps</Label>
                    <Textarea
                      value={planForm.validation_steps}
                      onChange={(e) => setPlanForm({ ...planForm, validation_steps: e.target.value })}
                      placeholder='One step per line, e.g.&#10;Run evaluation harness&#10;Check latency metrics&#10;Verify no PII in responses'
                    />
                  </div>
                  <div className='grid gap-2'>
                    <Label>Scheduled Date</Label>
                    <DatePicker
                      selected={planForm.scheduled_date ? new Date(planForm.scheduled_date) : undefined}
                      onSelect={(date) => 
                        setPlanForm({ 
                          ...planForm, 
                          scheduled_date: date ? date.toISOString().split('T')[0] : '' 
                        })
                      }
                      placeholder='Pick a date'
                    />
                  </div>
                  <div className='flex items-center gap-2'>
                    <Checkbox
                      checked={planForm.human_approved}
                      onCheckedChange={(checked) =>
                        setPlanForm({ ...planForm, human_approved: !!checked })
                      }
                    />
                    <Label>I have reviewed and approve this maintenance plan</Label>
                  </div>
                  <div className='flex gap-2'>
                    <Button
                      onClick={() => handleSavePlan(displayedIncident.id)}
                      disabled={updateIncident.isPending}
                    >
                      {updateIncident.isPending ? 'Saving...' : 'Save Plan'}
                    </Button>
                    <Button
                      variant='outline'
                      onClick={() => startEval.mutate('full', {
                        onSuccess: () => toast.success('Evaluation scheduled for this service'),
                        onError: () => toast.error('Failed to schedule evaluation. Please try again.'),
                      })}
                      disabled={startEval.isPending}
                    >
                      {startEval.isPending ? 'Scheduling...' : 'Schedule Evaluation Run'}
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        ) : (
          <div className='rounded-md border'>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Title</TableHead>
                  <TableHead>Severity</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Approved</TableHead>
                  <TableHead>Created</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {isLoading && (
                  <TableRow>
                    <TableCell colSpan={5} className='text-center'>Loading...</TableCell>
                  </TableRow>
                )}
                {incidents?.map((i) => (
                  <TableRow
                    key={i.id}
                    className='cursor-pointer'
                    onClick={() => {
                      setDetailIncidentId(i.id)
                      setDetailIncident(i)
                      setDraftSummary(i.llm_summary || '')
                      setDraftRootCauses(i.llm_root_cause || '')
                      initPlanForm(i)
                    }}
                  >
                    <TableCell className='font-medium'>{i.title}</TableCell>
                    <TableCell>
                      <Badge variant={severityColors[i.severity] || 'secondary'}>
                        {i.severity}
                      </Badge>
                    </TableCell>
                    <TableCell>
                      <Badge variant={statusColors[i.status] || 'secondary'}>
                        {i.status}
                      </Badge>
                    </TableCell>
                    <TableCell>{i.human_approved ? 'Yes' : 'No'}</TableCell>
                    <TableCell>{formatDateTime(i.created_at)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        )}
      </Main>
    </>
  )
}
