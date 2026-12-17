import { Link as RouterLink, useRouterState } from "@tanstack/react-router"
import type { LucideIcon } from "lucide-react"
import { useEffect } from "react"
import { useTranslation } from "react-i18next"

import {
  SidebarGroup,
  SidebarGroupContent,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from "@/components/ui/sidebar"

export type NavItemKey =
  | "dashboard"
  | "items"
  | "admin"
  | "administrative"
  | "positions"
  | "employees"
  | "costCenters"

export type Item = {
  icon: LucideIcon
  titleKey: NavItemKey
  path: string
}

interface MainProps {
  items: Item[]
}

const routesWithSearch = new Set([
  "/administrative",
  "/positions",
  "/employees",
  "/cost-centers",
])

function routeSearchStorageKey(path: string) {
  return `dawnAI.route-search.${path}`
}

function getRememberedRouteSearch(path: string) {
  if (!routesWithSearch.has(path)) return undefined
  const stored = sessionStorage.getItem(routeSearchStorageKey(path))
  if (!stored) return undefined
  try {
    const search: unknown = JSON.parse(stored)
    if (search && typeof search === "object" && !Array.isArray(search)) {
      return search as Record<string, unknown>
    }
  } catch {
    sessionStorage.removeItem(routeSearchStorageKey(path))
  }
  return undefined
}

export function Main({ items }: MainProps) {
  const { t } = useTranslation()
  const { isMobile, setOpenMobile } = useSidebar()
  const router = useRouterState()
  const currentPath = router.location.pathname

  useEffect(() => {
    if (routesWithSearch.has(currentPath)) {
      sessionStorage.setItem(
        routeSearchStorageKey(currentPath),
        JSON.stringify(router.location.search),
      )
    }
  }, [currentPath, router.location.search])

  const handleMenuClick = () => {
    if (isMobile) {
      setOpenMobile(false)
    }
  }

  return (
    <SidebarGroup>
      <SidebarGroupContent>
        <SidebarMenu>
          {items.map((item) => {
            const isActive = currentPath === item.path
            const title = t(`nav.${item.titleKey}`)

            return (
              <SidebarMenuItem key={item.titleKey}>
                <SidebarMenuButton tooltip={title} isActive={isActive} asChild>
                  <RouterLink
                    to={item.path}
                    search={getRememberedRouteSearch(item.path)}
                    onClick={handleMenuClick}
                  >
                    <item.icon />
                    <span>{title}</span>
                  </RouterLink>
                </SidebarMenuButton>
              </SidebarMenuItem>
            )
          })}
        </SidebarMenu>
      </SidebarGroupContent>
    </SidebarGroup>
  )
}
