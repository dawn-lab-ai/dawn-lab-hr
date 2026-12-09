import { Pencil, Plus, Trash2 } from "lucide-react"
import {
  createContext,
  type Dispatch,
  type FormEvent,
  type ReactNode,
  type SetStateAction,
  useContext,
  useState,
} from "react"

import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { companies, positions as initialPositions } from "./data"

type PositionRecord = {
  company: string
  code: string
  name: string
}

type EditorState = {
  mode: "create" | "edit"
  position?: PositionRecord
}

const PositionDataContext = createContext<{
  data: PositionRecord[]
  setData: Dispatch<SetStateAction<PositionRecord[]>>
} | null>(null)

export function PositionDataProvider({ children }: { children: ReactNode }) {
  const [data, setData] = useState<PositionRecord[]>(initialPositions)
  return (
    <PositionDataContext.Provider value={{ data, setData }}>
      {children}
    </PositionDataContext.Provider>
  )
}

export function usePositions() {
  const context = useContext(PositionDataContext)
  if (!context)
    throw new Error("PositionWorkspace requires PositionDataProvider")
  return context
}

function PositionForm({
  editor,
  defaultCompany,
  positions,
  onClose,
  onSave,
}: {
  editor: EditorState
  defaultCompany: string
  positions: PositionRecord[]
  onClose: () => void
  onSave: (position: PositionRecord, original?: PositionRecord) => void
}) {
  const current = editor.position
  const [name, setName] = useState(current?.name ?? "")
  const [code, setCode] = useState(current?.code ?? "")
  const [company, setCompany] = useState(current?.company ?? defaultCompany)
  const [error, setError] = useState("")

  const submit = (event: FormEvent) => {
    event.preventDefault()
    if (!name.trim() || !code.trim() || !company) return
    const duplicate = positions.some(
      (position) =>
        position.company === company &&
        position.code.toLowerCase() === code.trim().toLowerCase() &&
        (position.code !== current?.code ||
          position.company !== current?.company),
    )
    if (duplicate) {
      setError("职位编码须在所属公司内唯一")
      return
    }
    onSave({ name: name.trim(), code: code.trim(), company }, current)
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-md">
        <form onSubmit={submit} className="space-y-4">
          <DialogHeader>
            <DialogTitle>
              {editor.mode === "create" ? "新增职位" : "编辑职位"}
            </DialogTitle>
            <DialogDescription>
              名称与职位编码均可维护；编码允许显式纠错，但在所属公司内不得重复。
            </DialogDescription>
          </DialogHeader>
          <label className="block space-y-1.5" htmlFor="position-company">
            <span className="text-sm font-medium">所属公司</span>
            <select
              id="position-company"
              value={company}
              onChange={(event) => {
                setCompany(event.target.value)
                setError("")
              }}
              className="border-input bg-background h-9 w-full rounded-md border px-3 text-sm"
              data-testid="position-company-input"
            >
              {companies.map((item) => (
                <option key={item.code} value={item.name}>
                  {item.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block space-y-1.5" htmlFor="position-name">
            <span className="text-sm font-medium">职位名称</span>
            <Input
              id="position-name"
              required
              value={name}
              onChange={(event) => setName(event.target.value)}
              data-testid="position-name-input"
            />
          </label>
          <label className="block space-y-1.5" htmlFor="position-code">
            <span className="text-sm font-medium">职位编码</span>
            <Input
              id="position-code"
              required
              value={code}
              onChange={(event) => {
                setCode(event.target.value)
                setError("")
              }}
              data-testid="position-code-input"
            />
          </label>
          {error && (
            <p className="text-sm text-destructive" role="alert">
              {error}
            </p>
          )}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              取消
            </Button>
            <Button type="submit" data-testid="save-position">
              保存
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

export function PositionWorkspace({ company }: { company: string }) {
  const { data, setData } = usePositions()
  const [editor, setEditor] = useState<EditorState | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<PositionRecord | null>(null)
  const visiblePositions = data.filter(
    (position) => !company || position.company === company,
  )

  const savePosition = (next: PositionRecord, original?: PositionRecord) => {
    setData((current) =>
      original
        ? current.map((position) =>
            position.code === original.code &&
            position.company === original.company
              ? next
              : position,
          )
        : [...current, next],
    )
    setEditor(null)
  }

  return (
    <section className="space-y-3" data-testid="position-workspace">
      <div className="flex items-center justify-between gap-3 rounded-lg border bg-card p-3">
        <Button
          size="sm"
          onClick={() => setEditor({ mode: "create" })}
          data-testid="new-position"
        >
          <Plus />
          新增职位
        </Button>
        <span className="text-xs text-muted-foreground">
          当前显示 {visiblePositions.length} 个职位
        </span>
      </div>
      <div className="overflow-hidden rounded-lg border bg-card">
        {visiblePositions.map((position) => (
          <div
            key={`${position.company}-${position.code}`}
            className="flex items-center justify-between gap-4 border-b px-4 py-3 last:border-0"
            data-testid={`position-row-${position.company}-${position.code}`}
          >
            <div className="min-w-0">
              <p className="font-medium">{position.name}</p>
              <p className="mt-1 text-xs text-muted-foreground">
                {position.company}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              <code className="rounded bg-muted px-2 py-1 text-xs">
                {position.code}
              </code>
              <Button
                variant="outline"
                size="icon-sm"
                title="编辑职位"
                aria-label={`编辑职位：${position.name}`}
                data-testid={`edit-position-${position.code}`}
                onClick={() => setEditor({ mode: "edit", position })}
              >
                <Pencil />
              </Button>
              <Button
                variant="ghost"
                size="icon-sm"
                title="删除职位"
                aria-label={`删除职位：${position.name}`}
                data-testid={`delete-position-${position.code}`}
                onClick={() => setDeleteTarget(position)}
              >
                <Trash2 />
              </Button>
            </div>
          </div>
        ))}
        {visiblePositions.length === 0 && (
          <div className="py-16 text-center text-sm text-muted-foreground">
            当前公司范围内没有职位
          </div>
        )}
      </div>

      {editor && (
        <PositionForm
          key={`${editor.mode}-${editor.position?.company ?? company}-${editor.position?.code ?? "new"}`}
          editor={editor}
          defaultCompany={company || companies[0].name}
          positions={data}
          onClose={() => setEditor(null)}
          onSave={savePosition}
        />
      )}

      <Dialog
        open={deleteTarget !== null}
        onOpenChange={(open) => !open && setDeleteTarget(null)}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>删除{deleteTarget?.name}</DialogTitle>
            <DialogDescription>
              仅演示职位删除交互；正式实现必须先检查员工引用，存在引用时应停用而非删除。
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>
              取消
            </Button>
            <Button
              variant="destructive"
              data-testid="confirm-delete-position"
              onClick={() => {
                setData((current) =>
                  current.filter(
                    (position) =>
                      position.code !== deleteTarget?.code ||
                      position.company !== deleteTarget?.company,
                  ),
                )
                setDeleteTarget(null)
              }}
            >
              确认删除
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </section>
  )
}
