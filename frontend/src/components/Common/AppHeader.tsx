import { useRouterState } from "@tanstack/react-router"
import { ChevronRight } from "lucide-react"
import { Fragment } from "react"
import { useTranslation } from "react-i18next"

import { Logo } from "@/components/Common/Logo"

const breadcrumbs = [
  { prefix: "/administrative", keys: ["foundation", "administrative"] },
  { prefix: "/admin", keys: ["admin"] },
  { prefix: "/settings", keys: ["settings"] },
  { prefix: "/", keys: ["dashboard"] },
] as const

export function AppHeader() {
  const { t } = useTranslation()
  const pathname = useRouterState({
    select: (state) => state.location.pathname,
  })
  const keys = breadcrumbs.find(({ prefix }) =>
    pathname.startsWith(prefix),
  )!.keys

  return (
    <div className="flex min-w-0 items-center gap-3">
      <div className="flex items-center gap-2" data-testid="header-brand">
        <Logo variant="icon" asLink={false} />
        <span className="hidden font-semibold sm:inline">dawnAI</span>
      </div>
      <ChevronRight className="size-4 text-muted-foreground" />
      <nav
        aria-label={t("breadcrumb.label")}
        className="flex min-w-0 items-center gap-2 text-sm"
        data-testid="business-breadcrumb"
      >
        {keys.map((key, index) => (
          <Fragment key={key}>
            {index > 0 && (
              <ChevronRight className="hidden size-4 text-muted-foreground md:inline" />
            )}
            <span
              className={
                index === keys.length - 1
                  ? "truncate"
                  : "hidden text-muted-foreground md:inline"
              }
            >
              {t(`nav.${key}`)}
            </span>
          </Fragment>
        ))}
      </nav>
    </div>
  )
}
