import {
  Compass,
  LayoutDashboard,
  Server,
  AlertTriangle,
  ShieldCheck,
  Command,
} from 'lucide-react'
import { type SidebarData } from '../types'

export const sidebarData: SidebarData = {
  user: {
    name: 'AI Ops Admin',
    email: 'admin@aiops.local',
    avatar: '/avatars/shadcn.jpg',
  },
  teams: [
    {
      name: 'AI Ops Control Room',
      logo: Command,
      plan: 'v1.0',
    },
  ],
  navGroups: [
    {
      title: 'Modules',
      items: [
        {
          title: 'Overview',
          url: '/',
          icon: Compass,
        },
        {
          title: 'Monitoring',
          url: '/monitoring',
          icon: LayoutDashboard,
        },
        {
          title: 'Service Registry',
          url: '/registry',
          icon: Server,
        },
        {
          title: 'Incidents',
          url: '/incidents',
          icon: AlertTriangle,
        },
        {
          title: 'Governance',
          url: '/governance',
          icon: ShieldCheck,
        },
      ],
    },
  ],
}
