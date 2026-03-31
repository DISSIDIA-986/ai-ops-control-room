import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { useAuthStore } from '@/stores/auth-store'
import { Header } from '@/components/layout/header'
import { Main } from '@/components/layout/main'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import type { AuditLogEntry } from '@/types'
import { formatDateTime } from '@/lib/utils'

export function Governance() {
  const user = useAuthStore((s) => s.auth.user)
  const isAdmin = user?.role?.includes('admin')
  const [exportDays, setExportDays] = useState(30)

  const { data: auditLog, isLoading } = useQuery({
    queryKey: ['audit-log'],
    queryFn: () => api.get<AuditLogEntry[]>('/governance/audit-log'),
    enabled: !!isAdmin,
  })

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
                        <TableCell colSpan={5} className='text-center'>Loading...</TableCell>
                      </TableRow>
                    )}
                    {auditLog?.map((e) => (
                      <TableRow key={e.id}>
                        <TableCell>{e.username}</TableCell>
                        <TableCell>{e.action}</TableCell>
                        <TableCell>{e.target_table}</TableCell>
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
