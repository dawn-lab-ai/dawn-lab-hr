import {
  Building2,
  ChevronDown,
  ChevronRight,
  FolderTree,
  Network,
  Pencil,
  Plus,
  Trash2,
} from "lucide-react"
import {
  createContext,
  type Dispatch,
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
import { cn } from "@/lib/utils"
import { companies, costCenters, departments } from "./data"

type TreePage = "organization" | "cost-centers"

type TreeNode = {
  id: string
  name: string
  code: string
  children: TreeNode[]
}

type EditorState = {
  mode: "create" | "edit"
  node?: TreeNode
  parentId?: string
  targetCompany: string
}

const buildOrganizationTrees = (): TreeNode[] =>
  companies.map((company) => ({
    id: `company-${company.code}`,
    name: company.name,
    code: company.code,
    children: departments
      .filter((department) => department.company === company.name)
      .map((department, departmentIndex) => {
        const departmentCode = `D-${company.code}-${String(departmentIndex + 1).padStart(2, "0")}`
        return {
          id: departmentCode,
          name: department.name,
          code: departmentCode,
          children: department.children.map((child, childIndex) => ({
            id: `${departmentCode}-${childIndex + 1}`,
            name: child,
            code: `${departmentCode}-${childIndex + 1}`,
            children: [],
          })),
        }
      }),
  }))

const buildCostCenterTrees = (): TreeNode[] => {
  const roots: TreeNode[] = companies.map((company) => ({
    id: `cost-company-${company.code}`,
    name: company.name,
    code: company.code,
    children: [],
  }))
  const nodeMap = new Map<string, TreeNode>()

  for (const center of costCenters) {
    const node: TreeNode = {
      id: center.code,
      name: center.name,
      code: center.code,
      children: [],
    }
    nodeMap.set(`${center.company}/${center.path.join("/")}`, node)
    if (center.path.length === 1) {
      roots.find((root) => root.name === center.company)?.children.push(node)
    } else {
      const parent = nodeMap.get(
        `${center.company}/${center.path.slice(0, -1).join("/")}`,
      )
      parent?.children.push(node)
    }
  }
  return roots
}

type TreeData = Record<TreePage, TreeNode[]>
type TreeDataContextValue = {
  data: TreeData
  setData: Dispatch<SetStateAction<TreeData>>
}

const TreeDataContext = createContext<TreeDataContextValue | null>(null)

export function TreeDataProvider({ children }: { children: ReactNode }) {
  const [data, setData] = useState<TreeData>(() => ({
    organization: buildOrganizationTrees(),
    "cost-centers": buildCostCenterTrees(),
  }))

  return (
    <TreeDataContext.Provider value={{ data, setData }}>
      {children}
    </TreeDataContext.Provider>
  )
}

function useTreeData(page: TreePage) {
  const context = useContext(TreeDataContext)
  if (!context) throw new Error("TreeWorkspace requires TreeDataProvider")

  return {
    trees: context.data[page],
    setTrees: (updater: (current: TreeNode[]) => TreeNode[]) =>
      context.setData((current) => ({
        ...current,
        [page]: updater(current[page]),
      })),
  }
}

export function useDepartmentChoices(company: string) {
  const context = useContext(TreeDataContext)
  if (!context) throw new Error("Employee form requires TreeDataProvider")

  const root = context.data.organization.find((node) => node.name === company)
  if (!root) return []

  const walk = (
    nodes: TreeNode[],
    parentPath: string[],
  ): Array<{ name: string; code: string; label: string }> =>
    nodes.flatMap((node) => {
      const path = [...parentPath, node.name]
      return [
        {
          name: node.name,
          code: node.code,
          label: `${company} / ${path.join(" / ")} · ${node.code}`,
        },
        ...walk(node.children, path),
      ]
    })

  return walk(root.children, [])
}

const allNodeIds = (nodes: TreeNode[]): string[] =>
  nodes.flatMap((node) => [node.id, ...allNodeIds(node.children)])

const countNodes = (nodes: TreeNode[]): number =>
  nodes.reduce((count, node) => count + 1 + countNodes(node.children), 0)

const addChild = (
  nodes: TreeNode[],
  parentId: string,
  child: TreeNode,
): TreeNode[] =>
  nodes.map((node) =>
    node.id === parentId
      ? { ...node, children: [...node.children, child] }
      : { ...node, children: addChild(node.children, parentId, child) },
  )

const updateNode = (
  nodes: TreeNode[],
  nodeId: string,
  name: string,
  code: string,
): TreeNode[] =>
  nodes.map((node) =>
    node.id === nodeId
      ? { ...node, name, code }
      : { ...node, children: updateNode(node.children, nodeId, name, code) },
  )

const removeNode = (nodes: TreeNode[], nodeId: string): TreeNode[] =>
  nodes
    .filter((node) => node.id !== nodeId)
    .map((node) => ({ ...node, children: removeNode(node.children, nodeId) }))

const containsNode = (node: TreeNode, nodeId: string): boolean =>
  node.id === nodeId ||
  node.children.some((child) => containsNode(child, nodeId))

const flattenNodes = (nodes: TreeNode[]): TreeNode[] =>
  nodes.flatMap((node) => [node, ...flattenNodes(node.children)])

function TreeNodeRow({
  page,
  node,
  depth,
  expanded,
  onToggle,
  onAdd,
  onEdit,
  onDelete,
}: {
  page: TreePage
  node: TreeNode
  depth: number
  expanded: Set<string>
  onToggle: (nodeId: string) => void
  onAdd: (node: TreeNode) => void
  onEdit: (node: TreeNode) => void
  onDelete: (node: TreeNode) => void
}) {
  const isExpanded = expanded.has(node.id)
  const hasChildren = node.children.length > 0
  const Icon =
    depth === 0 ? Building2 : page === "organization" ? FolderTree : Network
  const addLabel =
    page === "organization"
      ? depth === 0
        ? "新增部门"
        : "新增下级部门"
      : depth === 0
        ? "新增顶级成本中心"
        : "新增下级成本中心"

  return (
    <div data-testid={`tree-node-${node.id}`}>
      <div className="group flex min-h-11 items-center gap-1 rounded-md px-2 py-1.5 transition-colors hover:bg-muted/40">
        {hasChildren ? (
          <button
            type="button"
            aria-label={`${isExpanded ? "收起" : "展开"} ${node.name}`}
            onClick={() => onToggle(node.id)}
            className="inline-flex size-6 shrink-0 items-center justify-center rounded text-muted-foreground hover:bg-accent hover:text-foreground"
          >
            {isExpanded ? (
              <ChevronDown className="size-4" />
            ) : (
              <ChevronRight className="size-4" />
            )}
          </button>
        ) : (
          <span className="size-6 shrink-0" />
        )}
        <Icon
          className={cn(
            "size-4 shrink-0",
            depth === 0 ? "text-primary-text" : "text-muted-foreground",
          )}
        />
        <span
          className={cn(
            "min-w-0 flex-1 truncate text-sm",
            depth === 0 && "font-semibold",
          )}
        >
          {node.name}
        </span>
        <code className="hidden rounded bg-muted px-1.5 py-0.5 text-[10px] text-muted-foreground sm:inline">
          {node.code}
        </code>
        <div className="flex shrink-0 items-center gap-0.5 md:opacity-0 md:transition-opacity md:focus-within:opacity-100 md:group-hover:opacity-100">
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`${addLabel}：${node.name}`}
            title={addLabel}
            data-testid={`add-node-${node.id}`}
            onClick={() => onAdd(node)}
          >
            <Plus />
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`编辑：${node.name}`}
            title="编辑"
            data-testid={`edit-node-${node.id}`}
            onClick={() => onEdit(node)}
          >
            <Pencil />
          </Button>
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`删除：${node.name}`}
            title={hasChildren ? "有下级节点，不可删除" : "删除"}
            data-testid={`delete-node-${node.id}`}
            disabled={hasChildren}
            onClick={() => onDelete(node)}
          >
            <Trash2 />
          </Button>
        </div>
      </div>
      {hasChildren && isExpanded && (
        <div className="ml-5 border-l pl-2">
          {node.children.map((child) => (
            <TreeNodeRow
              key={child.id}
              page={page}
              node={child}
              depth={depth + 1}
              expanded={expanded}
              onToggle={onToggle}
              onAdd={onAdd}
              onEdit={onEdit}
              onDelete={onDelete}
            />
          ))}
        </div>
      )}
    </div>
  )
}

export function TreeWorkspace({
  page,
  company,
}: {
  page: TreePage
  company: string
}) {
  const { trees, setTrees } = useTreeData(page)
  const [expanded, setExpanded] = useState<Set<string>>(
    () =>
      new Set(
        allNodeIds(
          page === "organization"
            ? buildOrganizationTrees()
            : buildCostCenterTrees(),
        ),
      ),
  )
  const [editor, setEditor] = useState<EditorState | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<TreeNode | null>(null)
  const [name, setName] = useState("")
  const [code, setCode] = useState("")
  const [codeError, setCodeError] = useState("")
  const [targetCompany, setTargetCompany] = useState("")

  const visibleTrees = trees.filter((root) => !company || root.name === company)
  const nodeLabel = page === "organization" ? "部门" : "成本中心"

  const rootForNode = (nodeId: string) =>
    trees.find((root) => containsNode(root, nodeId))?.name ??
    trees[0]?.name ??
    ""

  const openCreate = (parent?: TreeNode) => {
    const target = parent
      ? rootForNode(parent.id)
      : company || trees[0]?.name || ""
    setTargetCompany(target)
    setName("")
    setCode("")
    setCodeError("")
    setEditor({ mode: "create", parentId: parent?.id, targetCompany: target })
  }

  const openEdit = (node: TreeNode) => {
    setTargetCompany(rootForNode(node.id))
    setName(node.name)
    setCode(node.code)
    setCodeError("")
    setEditor({ mode: "edit", node, targetCompany: rootForNode(node.id) })
  }

  const saveNode = () => {
    if (!editor || !name.trim() || !code.trim()) return
    const trimmedName = name.trim()
    const trimmedCode = code.trim()
    const editingCompany =
      editor.mode === "edit" &&
      editor.node &&
      trees.some((root) => root.id === editor.node?.id)
    const creatingCompany =
      page === "organization" && editor.mode === "create" && !editor.parentId
    const ownerCompany = editor.node
      ? rootForNode(editor.node.id)
      : targetCompany
    const scope =
      editingCompany || creatingCompany
        ? trees
        : trees.filter((root) => root.name === ownerCompany)
    const duplicate = flattenNodes(scope).some(
      (node) =>
        node.id !== editor.node?.id &&
        node.code.toLowerCase() === trimmedCode.toLowerCase(),
    )
    if (duplicate) {
      setCodeError(
        editingCompany || creatingCompany
          ? "公司编码须在集团内唯一"
          : `${nodeLabel}编码须在所属公司内唯一`,
      )
      return
    }
    setCodeError("")

    if (editor.mode === "edit" && editor.node) {
      setTrees((current) =>
        updateNode(current, editor.node!.id, trimmedName, trimmedCode),
      )
    } else {
      const id = `NODE-${Date.now()}`
      const newNode: TreeNode = {
        id,
        name: trimmedName,
        code: trimmedCode,
        children: [],
      }
      if (creatingCompany) {
        setTrees((current) => [...current, newNode])
      } else {
        const parentId =
          editor.parentId ??
          trees.find((root) => root.name === targetCompany)?.id
        if (!parentId) return
        setTrees((current) => addChild(current, parentId, newNode))
        setExpanded((current) => new Set([...current, parentId]))
      }
    }
    setEditor(null)
  }

  const toggleNode = (nodeId: string) => {
    setExpanded((current) => {
      const next = new Set(current)
      if (next.has(nodeId)) next.delete(nodeId)
      else next.add(nodeId)
      return next
    })
  }

  const isRootCompanyCreate =
    page === "organization" && editor?.mode === "create" && !editor.parentId
  const isRootCompanyEdit =
    editor?.mode === "edit" &&
    editor.node &&
    trees.some((root) => root.id === editor.node?.id)
  const codeLabel =
    isRootCompanyCreate || isRootCompanyEdit
      ? "公司编码"
      : page === "organization"
        ? "部门编码"
        : "成本中心编码"
  const editorTitle =
    editor?.mode === "edit"
      ? `编辑${isRootCompanyEdit ? "公司" : nodeLabel}`
      : isRootCompanyCreate
        ? "新增公司"
        : `新增${nodeLabel}`

  return (
    <section className="space-y-3" data-testid={`${page}-tree`}>
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-card px-3 py-3">
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            onClick={() => openCreate()}
            data-testid={`new-root-${page}`}
          >
            <Plus />
            {page === "organization" ? "新增公司" : "新增成本中心"}
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setExpanded(new Set(allNodeIds(trees)))}
          >
            展开全部
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setExpanded(new Set())}
          >
            收起全部
          </Button>
        </div>
        <span className="text-xs text-muted-foreground">
          当前显示 {countNodes(visibleTrees)} 个节点 · 有下级的节点不可删除
        </span>
      </div>

      <div className="rounded-lg border bg-card p-2">
        {visibleTrees.map((root) => (
          <div key={root.id} className="border-b py-1 last:border-0">
            <TreeNodeRow
              page={page}
              node={root}
              depth={0}
              expanded={expanded}
              onToggle={toggleNode}
              onAdd={openCreate}
              onEdit={openEdit}
              onDelete={setDeleteTarget}
            />
          </div>
        ))}
        {visibleTrees.length === 0 && (
          <div className="py-16 text-center text-sm text-muted-foreground">
            当前公司范围内没有节点
          </div>
        )}
      </div>

      <Dialog
        open={editor !== null}
        onOpenChange={(open) => !open && setEditor(null)}
      >
        <DialogContent className="sm:max-w-md">
          <form
            onSubmit={(event) => {
              event.preventDefault()
              saveNode()
            }}
            className="space-y-4"
          >
            <DialogHeader>
              <DialogTitle>{editorTitle}</DialogTitle>
              <DialogDescription>
                仅修改原型内存数据，不会写入后端。
              </DialogDescription>
            </DialogHeader>
            {editor?.mode === "create" &&
              page === "cost-centers" &&
              !editor.parentId && (
                <label className="block space-y-1.5">
                  <span className="text-sm font-medium">所属公司</span>
                  <select
                    aria-label="新增成本中心所属公司"
                    value={targetCompany}
                    onChange={(event) => setTargetCompany(event.target.value)}
                    className="border-input bg-background h-9 w-full rounded-md border px-3 text-sm"
                  >
                    {trees.map((root) => (
                      <option key={root.id} value={root.name}>
                        {root.name}
                      </option>
                    ))}
                  </select>
                </label>
              )}
            <label className="block space-y-1.5" htmlFor="prototype-node-name">
              <span className="text-sm font-medium">
                {isRootCompanyCreate ? "公司名称" : `${nodeLabel}名称`}
              </span>
              <Input
                id="prototype-node-name"
                autoFocus
                required
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder={
                  isRootCompanyCreate
                    ? "请输入虚构公司名称"
                    : `请输入${nodeLabel}名称`
                }
                data-testid="node-name-input"
              />
            </label>
            <label className="block space-y-1.5" htmlFor="prototype-node-code">
              <span className="text-sm font-medium">{codeLabel}</span>
              <Input
                id="prototype-node-code"
                required
                value={code}
                onChange={(event) => {
                  setCode(event.target.value)
                  setCodeError("")
                }}
                placeholder={`请输入${codeLabel}`}
                data-testid="node-code-input"
              />
              <span className="text-xs text-muted-foreground">
                {codeLabel}在{codeLabel === "公司编码" ? "集团" : "所属公司"}
                内唯一，允许显式纠错但不得复用。
              </span>
              {codeError && (
                <span className="text-xs text-destructive" role="alert">
                  {codeError}
                </span>
              )}
            </label>
            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setEditor(null)}
              >
                取消
              </Button>
              <Button type="submit" data-testid="save-node">
                保存
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog
        open={deleteTarget !== null}
        onOpenChange={(open) => !open && setDeleteTarget(null)}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>删除{deleteTarget?.name}</DialogTitle>
            <DialogDescription>
              此操作只影响原型内存数据。有下级的节点不可删除，正式业务还需检查引用完整性。
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>
              取消
            </Button>
            <Button
              variant="destructive"
              data-testid="confirm-delete-node"
              onClick={() => {
                if (deleteTarget)
                  setTrees((current) => removeNode(current, deleteTarget.id))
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
