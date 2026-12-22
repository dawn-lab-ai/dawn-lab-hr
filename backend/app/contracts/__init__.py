"""进程内只读契约：后续模块访问基础管理当前视图的唯一入口。

本包聚合基础管理四个拥有者模块（行政组织、职位、员工、成本中心）发布的
进程内只读契约。后续模块（薪酬、成本统计等）只通过本包读取当前视图，
不读取 ORM 实体、Repository 或其他模块的数据表，也不让基础管理反向依赖
下游模型。

## 契约提供什么

- 员工：按当前工号的统一编码比较键精确匹配内部身份（
  :func:`~app.contracts.find_employee_id_by_code`）；按内部身份单个／批量
  读取当前视图（:func:`~app.contracts.get_employee_view`、
  :func:`~app.contracts.get_employee_views`）。旧工号永久占用但永不解析，
  不提供前缀、包含或模糊匹配。
- 公司、部门、职位、成本中心：按内部身份单个／批量读取当前编码、名称、
  状态及公司归属；部门与成本中心另支持读取当前父级和展开当前后代。

## 读取语义

- 沿既有引用读取默认包含停用档案和离职员工，并返回其状态；
  “仅启用”“仅在岗”由调用方依据返回的状态显式筛选，契约不在关联读取中
  隐式丢弃任何被引用对象。
- 契约只返回当前关系与当前值。离职员工的读取结果是冻结的离职快照；
  重新入职后同一内部身份返回被覆盖的新当前值。契约不提供任意历史时点或
  历史月份重建，也不返回金额汇总、预算、统计口径或下游专用宽表。

## 事务与所有权

- 所有函数只读。它们接收调用方的 ``Session``、沿用调用方事务、绝不内层
  提交，也绝不写入基础管理数据；需要共享事务的调用方保持对最外层事务的
  完整所有权。
- 契约只传稳定内部身份和公开当前视图，不暴露 ORM 实体、Repository 或
  内部领域对象；各视图只包含下游展示与匹配所需的当前字段。

## 下游期间事实的固化责任

基础管理不提供历史重建。下游若需要期间事实（某个月份、某笔单据时点的
归属或展示值），必须在自身业务单据或计算快照中保存内部身份以及所需的
编码／名称展示值。后续基础管理发生编码纠错、改名或归属变化时不会自动
回写下游快照；需要新数据时由下游显式重新读取并刷新自己的快照。
"""

from app.administrative.contract import (
    CompanyView,
    DepartmentView,
    expand_department_descendants,
    get_company_view,
    get_company_views,
    get_department_parent,
    get_department_view,
    get_department_views,
)
from app.cost_centers.contract import (
    CostCenterView,
    expand_cost_center_descendants,
    get_cost_center_parent,
    get_cost_center_view,
    get_cost_center_views,
)
from app.employees.contract import (
    EmployeeCostCenterView,
    EmployeeSupervisorView,
    EmployeeView,
    find_employee_id_by_code,
    get_employee_view,
    get_employee_views,
)
from app.positions.contract import (
    PositionView,
    get_position_view,
    get_position_views,
)

__all__ = [
    "CompanyView",
    "CostCenterView",
    "DepartmentView",
    "EmployeeCostCenterView",
    "EmployeeSupervisorView",
    "EmployeeView",
    "PositionView",
    "expand_cost_center_descendants",
    "expand_department_descendants",
    "find_employee_id_by_code",
    "get_company_view",
    "get_company_views",
    "get_cost_center_parent",
    "get_cost_center_view",
    "get_cost_center_views",
    "get_department_parent",
    "get_department_view",
    "get_department_views",
    "get_employee_view",
    "get_employee_views",
    "get_position_view",
    "get_position_views",
]
