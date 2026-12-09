import {
  ChevronLeft,
  ChevronRight,
  FlaskConical,
  Moon,
  Sun,
} from "lucide-react"
import { useEffect } from "react"

import { useTheme } from "@/components/theme-provider"
import { cn } from "@/lib/utils"
import {
  companyName,
  getCostCenter,
  getEmployee,
  type PrototypeSearch,
  type UpdateSearch,
  type VariantKey,
} from "./data"
import { capabilityItems, variantNames } from "./shared"

const variants: VariantKey[] = ["A", "B", "C"]

export function PrototypeSwitcher({
  search,
  updateSearch,
  employees,
}: {
  search: PrototypeSearch
  updateSearch: UpdateSearch
  employees: Parameters<typeof getEmployee>[0]
}) {
  const currentIndex = variants.indexOf(search.variant)
  const currentEmployee = getEmployee(employees, search.employeeId)
  const draftCenter = getCostCenter(search.centerDraft)
  const { resolvedTheme, setTheme } = useTheme()

  const cycle = (direction: -1 | 1) => {
    const nextIndex =
      (currentIndex + direction + variants.length) % variants.length
    updateSearch(
      { variant: variants[nextIndex], editor: false },
      { replace: false },
    )
  }

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return
      const target = event.target
      if (
        target instanceof Element &&
        target.closest(
          "input, textarea, select, [contenteditable=true], [role=listbox]",
        )
      ) {
        return
      }
      event.preventDefault()
      cycle(event.key === "ArrowLeft" ? -1 : 1)
    }
    window.addEventListener("keydown", handleKeyDown)
    return () => window.removeEventListener("keydown", handleKeyDown)
  })

  if (!import.meta.env.DEV) return null

  return (
    <div className="fixed bottom-4 left-1/2 z-[70] w-[calc(100%-1.5rem)] max-w-3xl -translate-x-1/2 rounded-2xl border border-white/15 bg-zinc-950 p-2 text-white shadow-2xl dark:border-zinc-700">
      <div className="flex items-center justify-between gap-2">
        <button
          type="button"
          aria-label="上一版原型"
          onClick={() => cycle(-1)}
          className="inline-flex size-9 shrink-0 items-center justify-center rounded-full transition-colors hover:bg-white/10"
        >
          <ChevronLeft className="size-5" />
        </button>
        <div className="flex min-w-0 flex-1 items-center justify-center gap-2">
          <FlaskConical className="size-4 shrink-0 text-zinc-400" />
          <div className="flex items-center gap-1 rounded-full bg-white/10 p-1">
            {variants.map((variant) => (
              <button
                type="button"
                key={variant}
                onClick={() =>
                  updateSearch({ variant, editor: false }, { replace: false })
                }
                className={cn(
                  "size-7 rounded-full text-xs font-semibold transition-colors",
                  variant === search.variant
                    ? "bg-white text-zinc-950"
                    : "text-zinc-400 hover:text-white",
                )}
              >
                {variant}
              </button>
            ))}
          </div>
          <div className="hidden min-w-0 sm:block">
            <p className="truncate text-sm font-medium">
              {search.variant} · {variantNames[search.variant]}
            </p>
            <p className="text-[11px] text-zinc-400">← → 键切换 · URL 可分享</p>
          </div>
        </div>
        <button
          type="button"
          aria-label={
            resolvedTheme === "light" ? "切换为深色主题" : "切换为浅色主题"
          }
          title={
            resolvedTheme === "light" ? "切换为深色主题" : "切换为浅色主题"
          }
          data-testid="theme-toggle"
          onClick={() => setTheme(resolvedTheme === "light" ? "dark" : "light")}
          className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-full px-3 text-xs text-zinc-300 transition-colors hover:bg-white/10 hover:text-white"
        >
          {resolvedTheme === "light" ? (
            <Moon className="size-4" />
          ) : (
            <Sun className="size-4" />
          )}
          <span className="hidden sm:inline">
            {resolvedTheme === "light" ? "浅色" : "深色"}
          </span>
        </button>
        <button
          type="button"
          aria-label="下一版原型"
          onClick={() => cycle(1)}
          className="inline-flex size-9 shrink-0 items-center justify-center rounded-full transition-colors hover:bg-white/10"
        >
          <ChevronRight className="size-5" />
        </button>
      </div>
      <div
        className="mt-1 truncate border-t border-white/10 px-3 pt-1.5 text-center font-mono text-[10px] text-zinc-400"
        title={JSON.stringify(search)}
        data-testid="prototype-state"
      >
        页面={capabilityItems.find((item) => item.key === search.page)?.label}
        {" · "}行政={companyName(search.employeeAdminCompany)}/
        {search.employeeAdminDepartment.split("/").pop() || "全部部门"}
        {" · "}成本={companyName(search.employeeCostCompany)}/
        {search.employeeCostCenter || "全部成本中心"}
        {" · "}状态={search.employeeCostStatus === "all" ? "全部" : "仅未分配"}
        {currentEmployee && ` · 员工=${currentEmployee.name}`}
        {search.editor &&
          ` · 草稿=${draftCenter ? `${draftCenter.company}/${draftCenter.path.join("/")}/${draftCenter.code}` : "未分配"}`}
      </div>
    </div>
  )
}
