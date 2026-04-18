import { useState } from 'react'
import { Loader2 } from 'lucide-react'
import { toast } from 'sonner'
import {
  useServices,
  useCreateService,
  useUpdateService,
  useDeleteService,
  useTestConnection,
} from '@/hooks/use-services'
import { useAuthStore } from '@/stores/auth-store'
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
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import type { Service, ServiceCreate } from '@/types'

const defaultForm: ServiceCreate = {
  name: '',
  owner: '',
  environment: 'dev',
  model_name: 'qwen3.5:4b',
  sensitivity: 'internal',
  endpoint_url: 'http://localhost:11434/v1',
}

const statusLabels: Record<string, string> = {
  active: 'Active',
  error: 'Error',
  inactive: 'Inactive',
}

export function Registry() {
  const { data: services, isLoading } = useServices()
  const createService = useCreateService()
  const updateService = useUpdateService()
  const deleteService = useDeleteService()
  const testConnection = useTestConnection()
  const [open, setOpen] = useState(false)
  const [editOpen, setEditOpen] = useState(false)
  const [form, setForm] = useState<ServiceCreate>(defaultForm)
  const [editForm, setEditForm] = useState<ServiceCreate>(defaultForm)
  const [editingService, setEditingService] = useState<Service | null>(null)
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false)
  const [serviceToDelete, setServiceToDelete] = useState<{ id: number; name: string } | null>(null)
  const [testingServiceId, setTestingServiceId] = useState<number | null>(null)
  const user = useAuthStore((s) => s.auth.user)
  const isViewer = user?.role?.includes('viewer')
  const isAdmin = user?.role?.includes('admin')

  const handleCreate = () => {
    createService.mutate(form, {
      onSuccess: () => {
        setOpen(false)
        setForm(defaultForm)
      },
    })
  }

  const handleTest = (id: number) => {
    const service = services?.find((s) => s.id === id)
    setTestingServiceId(id)
    testConnection.mutate(id, {
      onSuccess: (result) => {
        setTestingServiceId(null)
        if (result.success) {
          toast.success(`Connection successful! Latency: ${result.latency_ms?.toFixed(0)}ms`, {
            description: `Service: ${service?.name}`,
          })
        } else {
          toast.error(`Connection failed!`, {
            description: `Service: ${service?.name}`,
          })
        }
      },
      onError: () => {
        setTestingServiceId(null)
      },
    })
  }

  const handleEdit = (service: Service) => {
    setEditingService(service)
    setEditForm({
      name: service.name,
      owner: service.owner,
      environment: service.environment,
      model_name: service.model_name,
      sensitivity: service.sensitivity,
      endpoint_url: service.endpoint_url,
    })
    setEditOpen(true)
  }

  const handleUpdate = () => {
    if (!editingService) return
    updateService.mutate(
      { id: editingService.id, data: editForm },
      {
        onSuccess: () => {
          setEditOpen(false)
          setEditingService(null)
          setEditForm(defaultForm)
        },
      }
    )
  }

  return (
    <>
      <Header>
        <div className='flex items-center justify-between w-full'>
          <h1 className='text-xl font-bold'>Service Registry</h1>
          {!isViewer && (
            <Dialog open={open} onOpenChange={setOpen}>
              <DialogTrigger asChild>
                <Button>Add Service</Button>
              </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Register New Service</DialogTitle>
              </DialogHeader>
              <div className='grid gap-4 py-4'>
                <div className='grid gap-2'>
                  <Label>Name</Label>
                  <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
                </div>
                <div className='grid gap-2'>
                  <Label>Owner</Label>
                  <Input value={form.owner} onChange={(e) => setForm({ ...form, owner: e.target.value })} />
                </div>
                <div className='grid gap-2'>
                  <Label>Environment</Label>
                  <Select value={form.environment} onValueChange={(v) => setForm({ ...form, environment: v })}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value='dev'>Dev</SelectItem>
                      <SelectItem value='prod'>Prod</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className='grid gap-2'>
                  <Label>Model Name</Label>
                  <Input value={form.model_name} onChange={(e) => setForm({ ...form, model_name: e.target.value })} />
                </div>
                <div className='grid gap-2'>
                  <Label>Sensitivity</Label>
                  <Select value={form.sensitivity} onValueChange={(v) => setForm({ ...form, sensitivity: v })}>
                    <SelectTrigger><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value='public'>Public</SelectItem>
                      <SelectItem value='internal'>Internal</SelectItem>
                      <SelectItem value='confidential'>Confidential</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className='grid gap-2'>
                  <Label>Endpoint URL</Label>
                  <Input value={form.endpoint_url} onChange={(e) => setForm({ ...form, endpoint_url: e.target.value })} />
                </div>
                <Button onClick={handleCreate} disabled={createService.isPending}>
                  {createService.isPending ? 'Creating...' : 'Create'}
                </Button>
              </div>
            </DialogContent>
          </Dialog>
          )}
        </div>
      </Header>
      <Main>
        <div className='rounded-md border'>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Environment</TableHead>
                <TableHead>Model</TableHead>
                <TableHead>Status</TableHead>
                {!isViewer && <TableHead>Actions</TableHead>}
              </TableRow>
            </TableHeader>
            <TableBody>
              {isLoading && (
                <TableRow>
                  <TableCell colSpan={isViewer ? 4 : 5} className='text-center'>
                    <div className='flex items-center justify-center gap-2'>
                      <Loader2 className='h-4 w-4 animate-spin' />
                      Loading...
                    </div>
                  </TableCell>
                </TableRow>
              )}
              {services?.map((s) => (
                <TableRow key={s.id}>
                  <TableCell className='font-medium'>{s.name}</TableCell>
                  <TableCell>
                    <Badge variant={s.environment === 'prod' ? 'default' : 'secondary'}>
                      {s.environment}
                    </Badge>
                  </TableCell>
                  <TableCell>{s.model_name}</TableCell>
                  <TableCell>
                    <Badge variant={s.status === 'active' ? 'active' : 'destructive'}>
                      {statusLabels[s.status] || s.status}
                    </Badge>
                  </TableCell>
                  {!isViewer && (
                    <TableCell>
                      <div className='flex gap-2'>
                        <Button
                          size='sm'
                          variant='outline'
                          onClick={() => handleTest(s.id)}
                          disabled={testingServiceId !== null}
                          className='w-[100px] shrink-0'
                        >
                          {testingServiceId === s.id ? (
                            <>
                              <Loader2 className='mr-2 h-4 w-4 animate-spin' />
                              Testing
                            </>
                          ) : (
                            'Test'
                          )}
                        </Button>
                        <Button
                          size='sm'
                          variant='outline'
                          onClick={() => handleEdit(s)}
                          className='w-[70px] shrink-0'
                        >
                          Edit
                        </Button>
                        {isAdmin && (
                          <Button
                            size='sm'
                            variant='destructive'
                            onClick={() => {
                              setServiceToDelete({ id: s.id, name: s.name })
                              setDeleteDialogOpen(true)
                            }}
                            className='w-[70px] shrink-0'
                          >
                            Delete
                          </Button>
                        )}
                      </div>
                    </TableCell>
                  )}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </Main>
      <Dialog open={editOpen} onOpenChange={setEditOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Edit Service</DialogTitle>
          </DialogHeader>
          <div className='grid gap-4 py-4'>
            <div className='grid gap-2'>
              <Label>Name</Label>
              <Input value={editForm.name} onChange={(e) => setEditForm({ ...editForm, name: e.target.value })} />
            </div>
            <div className='grid gap-2'>
              <Label>Owner</Label>
              <Input value={editForm.owner} onChange={(e) => setEditForm({ ...editForm, owner: e.target.value })} />
            </div>
            <div className='grid gap-2'>
              <Label>Environment</Label>
              <Select value={editForm.environment} onValueChange={(v) => setEditForm({ ...editForm, environment: v })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value='dev'>Dev</SelectItem>
                  <SelectItem value='prod'>Prod</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className='grid gap-2'>
              <Label>Model Name</Label>
              <Input value={editForm.model_name} onChange={(e) => setEditForm({ ...editForm, model_name: e.target.value })} />
            </div>
            <div className='grid gap-2'>
              <Label>Sensitivity</Label>
              <Select value={editForm.sensitivity} onValueChange={(v) => setEditForm({ ...editForm, sensitivity: v })}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value='public'>Public</SelectItem>
                  <SelectItem value='internal'>Internal</SelectItem>
                  <SelectItem value='confidential'>Confidential</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className='grid gap-2'>
              <Label>Endpoint URL</Label>
              <Input value={editForm.endpoint_url} onChange={(e) => setEditForm({ ...editForm, endpoint_url: e.target.value })} />
            </div>
            <Button onClick={handleUpdate} disabled={updateService.isPending}>
              {updateService.isPending ? 'Saving...' : 'Save Changes'}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
      <AlertDialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Are you sure?</AlertDialogTitle>
            <AlertDialogDescription>
              This will permanently delete the service "{serviceToDelete?.name}". This action cannot be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel onClick={() => setServiceToDelete(null)}>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                if (serviceToDelete) {
                  deleteService.mutate(serviceToDelete.id)
                }
                setServiceToDelete(null)
              }}
              className='bg-destructive text-destructive-foreground hover:bg-destructive/90'
            >
              Delete
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </>
  )
}
