import {
  BriefcaseBusiness,
  Building2,
  CircleDollarSign,
  Home,
  UserRound,
  Users,
} from "lucide-react"

import { SidebarAppearance } from "@/components/Common/Appearance"
import { SidebarLanguageSwitcher } from "@/components/Common/LanguageSwitcher"
import { Logo } from "@/components/Common/Logo"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarHeader,
} from "@/components/ui/sidebar"
import useAuth from "@/hooks/useAuth"
import { type Item, Main } from "./Main"
import { User } from "./User"

const baseItems: Item[] = [
  { icon: Home, titleKey: "dashboard", path: "/" },
  {
    icon: Building2,
    titleKey: "administrative",
    path: "/administrative",
  },
  {
    icon: BriefcaseBusiness,
    titleKey: "positions",
    path: "/positions",
  },
  {
    icon: UserRound,
    titleKey: "employees",
    path: "/employees",
  },
  {
    icon: CircleDollarSign,
    titleKey: "costCenters",
    path: "/cost-centers",
  },
]

export function AppSidebar() {
  const { user: currentUser } = useAuth()

  const items: Item[] = currentUser?.is_superuser
    ? [...baseItems, { icon: Users, titleKey: "admin", path: "/admin" }]
    : baseItems

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="px-4 py-6 group-data-[collapsible=icon]:px-0 group-data-[collapsible=icon]:items-center">
        <Logo variant="responsive" />
      </SidebarHeader>
      <SidebarContent>
        <Main items={items} />
      </SidebarContent>
      <SidebarFooter>
        <SidebarAppearance />
        <SidebarLanguageSwitcher />
        <User user={currentUser} />
      </SidebarFooter>
    </Sidebar>
  )
}

export default AppSidebar
