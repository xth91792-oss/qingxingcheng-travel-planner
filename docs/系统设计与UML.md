# 系统设计与 UML

## 1. 系统概述

轻行程是一个本地运行的旅游景点与行程管理网站。目标用户为个人旅行者。用户通过景点库收集目的地信息，再创建包含日期、预算和景点的行程，系统计算景点门票合计、建议游览时长，并从已有数据生成统计视图。

### 需求分析

| 编号 | 需求 | 验收表现 |
|---|---|---|
| F1 | 景点资料管理 | 可新增、列表/搜索/筛选、编辑、删除景点 |
| F2 | 行程规划 | 可按城市、未来日期和预算创建行程，加入同城多个景点 |
| F3 | 行程查看 | 展示景点顺序、门票合计、总游览时长和预算余额 |
| F4 | 数据统计 | 展示城市/类别分布、城市门票均价及按月行程数 |
| N1 | 输入安全 | 参数绑定、HTML 转义、服务端字段和范围校验 |
| N2 | 易于运行 | Python + SQLite，本地命令启动，不需要独立数据库服务 |
| N3 | 易用性 | 中文界面、空状态提示、桌面和窄屏自适应 |

### 同类方案比较

| 方案 | 优点 | 局限 | 本系统取舍 |
|---|---|---|---|
| 在线地图/旅游平台 | POI 丰富，地图与导航成熟 | 常依赖联网、账号和第三方 API，功能边界不适合课堂展示 | 本地维护景点、路线和预算数据，启动简单 |
| 电子表格手工规划 | 灵活、易上手 | 缺少关联约束、统一校验和自动统计 | 用关系数据库保存关联，自动汇总票价和时长 |
| 轻行程 | 可控、无 API 密钥、适合作业演示 | 不含实时交通、地图导航和多用户同步 | 聚焦可完整实现与解释的基础业务闭环 |

## 2. 技术特点与架构

采用 Python 标准库 `http.server` 的轻量 MVC 风格：路由层处理 HTTP 请求、验证数据并调用 SQLite；呈现层转义用户数据并生成 HTML；SQLite 负责持久化和外键约束。样式由 CSS 媒体查询适配移动窄屏。

```mermaid
flowchart LR
  U[用户浏览器] -->|HTTP 表单/查询| R[Python HTTP 路由与校验]
  R -->|参数化 SQL| D[(SQLite 数据库)]
  D --> R
  R -->|数据上下文| T[HTML 呈现与转义]
  T -->|HTML + CSS| U
```

设计原则：关注点分离、单一职责、关系约束、服务端校验和渐进扩展。当前系统本地单用户运行，不包含认证和授权模块。

## 3. 功能模块与用例图

```mermaid
flowchart TB
  A[个人旅行者]
  subgraph S[轻行程系统]
    F1[维护景点信息]
    F2[搜索/筛选景点]
    F3[创建旅游行程]
    F4[查看行程与费用]
    F5[查看数据统计]
  end
  A --> F1
  A --> F2
  A --> F3
  A --> F4
  A --> F5
  F3 --> F2
```

### 主要用例：创建行程

前置条件：景点库存在所选城市的景点。基本流程：用户输入标题、城市、未来日期与预算 → 页面展示该城市景点 → 用户选择景点并填写备注 → 服务端校验字段和景点城市 → 写入 `plans` 与 `plan_items` → 跳转到行程详情。异常流程：无效日期、负预算、跨城景点或缺少必填值时显示错误并保留页面，不保存行程。

## 4. 静态模型

```mermaid
classDiagram
  class Attraction {
    +int id
    +string name
    +string city
    +string category
    +decimal ticket
    +decimal visit_hours
    +string description
  }
  class Plan {
    +int id
    +string title
    +string city
    +date travel_date
    +decimal budget
    +string notes
  }
  class PlanItem {
    +int plan_id
    +int attraction_id
    +int sort_order
  }
  Plan "1" --> "0..*" PlanItem : contains
  Attraction "1" --> "0..*" PlanItem : selected as
```

关系约束：`plan_items` 联合主键 `(plan_id, attraction_id)` 防止同一景点重复加入一条行程；外键级联删除行程明细；被引用景点设置 RESTRICT，防止删除后行程数据失真。

## 5. 动态模型

### 行程创建顺序图

```mermaid
sequenceDiagram
  actor User as 用户
  participant Browser as 浏览器
  participant App as Python HTTP 应用
  participant DB as SQLite
  User->>Browser: 填写行程并提交
  Browser->>App: POST /plans/new
  App->>App: 校验必填项、日期、预算
  App->>DB: 查询城市景点 ID
  DB-->>App: 返回匹配景点
  alt 所有字段及景点有效
    App->>DB: 插入 plans
    App->>DB: 插入 plan_items
    App-->>Browser: 重定向到行程详情
  else 校验失败
    App-->>Browser: 显示错误和表单
  end
  Browser-->>User: 展示结果
```

### 行程创建活动图

```mermaid
flowchart TD
  A([开始]) --> B[填写行程基本信息]
  B --> C{城市和日期有效?}
  C -- 否 --> E[提示并返回表单]
  C -- 是 --> D[选择同城景点]
  D --> F{景点与预算有效?}
  F -- 否 --> E
  F -- 是 --> G[保存行程和景点关联]
  G --> H[计算费用与游览时长]
  H --> I[展示行程详情]
  E --> B
  I --> J([结束])
```

## 6. 数据库与统计

`attractions(id, name, city, category, ticket, visit_hours, description, image_url, created_at)`：景点实体；`plans(id, title, city, travel_date, budget, notes, created_at)`：行程实体；`plan_items(plan_id, attraction_id, sort_order)`：多对多关联及顺序。

统计指标均由 SQL 聚合得到：城市景点数 `COUNT(*) GROUP BY city`；平均票价 `AVG(ticket)`；类别分布 `COUNT(*) GROUP BY category`；月度计划数 `substr(travel_date,1,7)` 分组；行程门票与时长对关联景点分别求 `SUM`。门票估算不包括交通、餐饮、住宿等支出。

## 7. 扩展性与限制

后续可增加行程编辑及景点排序、地图/路线 API、CSV/Excel 导出、多用户登录和权限。届时需补充账号表、访问控制、CSRF 防护、迁移工具、日志和生产部署配置。当前产品只为本地演示，未实现登录、CSRF token 或实时地图导航，因此不应直接暴露到公网。

## 8. 推荐路线、图片与批量导入

首次建库会加入武汉、北京和上海的示例景点，以及“北京经典三日游”“上海城市漫游两日”“武汉山水人文一日”三条预置攻略。系统有城市筛选、费用及建议游览时长汇总。景点照片来自 Wikimedia Commons，浏览器需联网；作者与许可参见 `图片来源.md`。

批量导入接受 XLSX 首个工作表或 UTF-8 CSV，必需列为 `name, city`，其余可选。程序限制上传 1 MB、解压后 12 MB 和 5000 行，先校验再事务写入，并跳过重复名称。
