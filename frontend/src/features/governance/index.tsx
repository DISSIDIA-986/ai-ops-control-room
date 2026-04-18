import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { useAuthStore } from '@/stores/auth-store'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Input } from '@/components/ui/input'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import type { AuditLogEntry } from '@/types'
import { formatDateTime } from '@/lib/utils'
import { Search, X } from 'lucide-react'

const ACTION_OPTIONS = [
  { value: 'all', label: 'All Actions' },
  { value: 'create', label: 'Create' },
  { value: 'update', label: 'Update' },
  { value: 'delete', label: 'Delete' },
  { value: 'approve', label: 'Approve' },
  { value: 'login', label: 'Login' },
  { value: 'post', label: 'Post' },
  { value: 'put', label: 'Put' },
  { value: 'patch', label: 'Patch' },
]

export function Governance() {
  const user = useAuthStore((s) => s.auth.user)
  const isAdmin = user?.role?.includes('admin')
  const [exportDays, setExportDays] = useState(30)
  
  // Audit log filters
  const [searchQuery, setSearchQuery] = useState('')
  const [actionFilter, setActionFilter] = useState('all')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')

  const { data: auditLog, isLoading } = useQuery({
    queryKey: ['audit-log', actionFilter, searchQuery, startDate, endDate],
    queryFn: () => {
      const params = new URLSearchParams()
      if (actionFilter && actionFilter !== 'all') params.append('action', actionFilter)
      if (searchQuery) params.append('search', searchQuery)
      if (startDate) params.append('start_date', new Date(startDate).toISOString())
      if (endDate) params.append('end_date', new Date(endDate).toISOString())
      
      const queryString = params.toString()
      const url = `/governance/audit-log${queryString ? `?${queryString}` : ''}`
      return api.get<AuditLogEntry[]>(url)
    },
    enabled: !!isAdmin,
  })

  const clearFilters = () => {
    setSearchQuery('')
    setActionFilter('all')
    setStartDate('')
    setEndDate('')
  }

  const hasActiveFilters = searchQuery || (actionFilter && actionFilter !== 'all') || startDate || endDate

  const handleExport = async () => {
    const data = await api.get<Record<string, unknown>>(`/governance/export?days=${exportDays}`)
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `compliance-export-${new Date().toISOString().split('T')[0]}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <>
      <Header>
        <h1 className='text-xl font-bold'>Governance & Compliance</h1>
      </Header>
      <Main>
        <Tabs defaultValue={isAdmin ? 'audit' : 'policy'}>
          <TabsList>
            {isAdmin && <TabsTrigger value='audit'>Audit Log</TabsTrigger>}
            <TabsTrigger value='policy'>Data Policy</TabsTrigger>
            {isAdmin && <TabsTrigger value='export'>Compliance Export</TabsTrigger>}
          </TabsList>

          {isAdmin && (
            <TabsContent value='audit'>
              {/* Filter Controls */}
              <div className='mb-4 space-y-3 rounded-md border p-4'>
                <div className='flex items-center justify-between'>
                  <h3 className='text-sm font-medium'>Filters</h3>
                  {hasActiveFilters && (
                    <Button variant='ghost' size='sm' onClick={clearFilters} className='h-8 gap-1 text-xs'>
                      <X className='h-3 w-3' />
                      Clear all
                    </Button>
                  )}
                </div>
                
                <div className='flex flex-wrap items-end gap-3'>
                  {/* Search input */}
                  <div className='flex-1 min-w-[200px] max-w-[300px]'>
                    <label className='text-xs text-muted-foreground mb-1 block'>Search</label>
                    <div className='relative'>
                      <Search className='absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground' />
                      <Input
                        placeholder='Search user or target...'
                        value={searchQuery}
                        onChange={(e) => setSearchQuery(e.target.value)}
                        className='pl-9 h-9'
                      />
                    </div>
                  </div>

                  {/* Action filter */}
                  <div className='w-[150px]'>
                    <label className='text-xs text-muted-foreground mb-1 block'>Action</label>
                    <Select value={actionFilter} onValueChange={setActionFilter}>
                      <SelectTrigger className='h-9'>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {ACTION_OPTIONS.map((opt) => (
                          <SelectItem key={opt.value} value={opt.value}>
                            {opt.label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </div>

                  {/* Date range */}
                  <div className='flex gap-2'>
                    <div>
                      <label className='text-xs text-muted-foreground mb-1 block'>From</label>
                      <input
                        type='date'
                        value={startDate}
                        onChange={(e) => setStartDate(e.target.value)}
                        className='h-9 rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm transition-colors'
                      />
                    </div>
                    <div>
                      <label className='text-xs text-muted-foreground mb-1 block'>To</label>
                      <input
                        type='date'
                        value={endDate}
                        onChange={(e) => setEndDate(e.target.value)}
                        className='h-9 rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm transition-colors'
                      />
                    </div>
                  </div>
                </div>

                {/* Active filters display */}
                {hasActiveFilters && (
                  <div className='flex flex-wrap gap-2 pt-2 border-t'>
                    <span className='text-xs text-muted-foreground'>Active:</span>
                    {searchQuery && (
                      <span className='text-xs bg-secondary px-2 py-1 rounded'>Search: {searchQuery}</span>
                    )}
                    {actionFilter && actionFilter !== 'all' && (
                      <span className='text-xs bg-secondary px-2 py-1 rounded'>Action: {actionFilter}</span>
                    )}
                    {startDate && (
                      <span className='text-xs bg-secondary px-2 py-1 rounded'>From: {startDate}</span>
                    )}
                    {endDate && (
                      <span className='text-xs bg-secondary px-2 py-1 rounded'>To: {endDate}</span>
                    )}
                  </div>
                )}
              </div>

              {/* Results count */}
              <div className='mb-2 text-sm text-muted-foreground'>
                {isLoading ? 'Loading...' : `${auditLog?.length || 0} entries found`}
              </div>

              {/* Audit Log Table */}
              <div className='rounded-md border'>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>User</TableHead>
                      <TableHead>Action</TableHead>
                      <TableHead>Target</TableHead>
                      <TableHead>IP</TableHead>
                      <TableHead>Timestamp</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {isLoading && (
                      <TableRow>
                        <TableCell colSpan={5} className='text-center py-8'>Loading...</TableCell>
                      </TableRow>
                    )}
                    {!isLoading && auditLog?.length === 0 && (
                      <TableRow>
                        <TableCell colSpan={5} className='text-center py-8 text-muted-foreground'>
                          No entries match your filters
                        </TableCell>
                      </TableRow>
                    )}
                    {auditLog?.map((e) => (
                      <TableRow key={e.id}>
                        <TableCell>{e.username}</TableCell>
                        <TableCell>
                          <span className='inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium bg-secondary'>
                            {e.action}
                          </span>
                        </TableCell>
                        <TableCell className='font-mono text-xs'>{e.target_table}</TableCell>
                        <TableCell>{e.ip_address || '—'}</TableCell>
                        <TableCell>{formatDateTime(e.timestamp)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </TabsContent>
          )}

          <TabsContent value='policy'>
            <div className='grid gap-4'>
              <Card>
                <CardHeader><CardTitle>Data Storage Policy</CardTitle></CardHeader>
                <CardContent className='text-sm space-y-2'>
                  <p>All data is synthetic (no real customer data).</p>
                  <p>Database: SQLite local file (app.db).</p>
                  <p>No data transmitted externally when using Ollama local mode.</p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle>Prompt Logging</CardTitle></CardHeader>
                <CardContent className='text-sm space-y-2'>
                  <p>All LLM interactions are logged in the audit trail.</p>
                  <p>Prompts and responses stored for incident summaries only.</p>
                  <p>No persistent logging of test connection prompts.</p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle>Privacy Routing</CardTitle></CardHeader>
                <CardContent className='text-sm space-y-2'>
                  <p>Local mode (Ollama): All data stays on-machine.</p>
                  <p>Cloud mode: Data sent to API provider.</p>
                  <p>Mode selection via environment variable.</p>
                </CardContent>
              </Card>
              <Card>
                <CardHeader><CardTitle>Access Control</CardTitle></CardHeader>
                <CardContent className='text-sm space-y-2'>
                  <p>3 roles: Admin (full), Maintainer (read/write), Viewer (read-only).</p>
                  <p>All mutations require authentication.</p>
                  <p>All changes recorded in audit log.</p>
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          {isAdmin && (
            <TabsContent value='export'>
              <Card>
                <CardHeader><CardTitle>Export Compliance Evidence</CardTitle></CardHeader>
                <CardContent className='space-y-4'>
                  <p className='text-sm text-muted-foreground'>
                    Download a JSON package containing evaluations, incidents, and audit log entries.
                  </p>
                  <div className='flex items-center gap-4'>
                    <label className='text-sm'>Period (days):</label>
                    <input
                      type='number'
                      value={exportDays}
                      onChange={(e) => setExportDays(Number(e.target.value))}
                      className='w-20 rounded border px-2 py-1'
                      min={1}
                      max={365}
                    />
                    <Button onClick={handleExport}>Export JSON</Button>
                  </div>
                </CardContent>
              </Card>
            </TabsContent>
          )}
        </Tabs>
      </Main>
    </>
  )
}
