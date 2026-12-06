---
name: code-style
description: stockManager 仓库的代码风格规范，约束重复代码、现代语言用法、简练优雅、文件/函数规模与测试代码质量。在编写、修改或评审 stockManager/backend、stockManager/front/src 及任一 tests/ 目录时遵循。
---

# 代码风格规范

在 stockManager 仓库内写代码时遵循以下规范。仓库架构与分层约定见 [stockmanager-project skill](../stockmanager-project/SKILL.md)；本文件只管「代码长什么样」。

**适用范围**：后端 `stockManager/backend/` 与 `stockManager/tests/`；前端 `stockManager/front/src/` 与 `stockManager/front/tests/`。Umi 生成目录（`src/.umi/`、`src/.umi-test/`）不要手改。

## 1. 不重复、不冗余

- **单一实现**：同一逻辑只允许存在一份。写新功能前先搜项目里是否已有等价实现（后端 `common/`、`services/`、`datasource/`；前端 `utils/`、`hooks/`、`components/`、`models/`、页面旁的 `*Stat.ts`），有则直接复用或小改扩展，不要复制粘贴后再改。
- **相似代码超过 3 处才抽象**；2 处相似允许重复，宁要两段直白代码也不要一个牵强的抽象。
- **不留临时代码**：调试用 `print` / `console.log`、注释掉的旧代码、`TODO`/`FIXME` 残留、只为「先跑通」的绕路逻辑，提交前必须清掉或转成正式实现。
- **不留死代码**：未被引用的函数、类型、常量、路由、样式一并删除；「以后可能用」不是保留理由，需要时从 git 历史找回。
- **不加无用防御**：不为「不可能发生」的情况写分支；信任项目内的类型契约与调用约定。

## 2. 现代语言风格

**Python（3.14）**

运行时与类型检查都是 3.14：[docker/Dockerfile.backend](../../../docker/Dockerfile.backend) 用 `python:3.14-slim`，[pyproject.toml](../../../pyproject.toml) 与 [pyrightconfig.json](../../../pyrightconfig.json) 的 `pythonVersion = "3.14"`。不要把代码降到 3.14 之前的写法。

- f-string 格式化；`pathlib.Path` 而非 `os.path`；`dict`/`set` 字面量与推导式。
- 类型注解完整（函数签名必写，Django 字段与 TypedDict 字段自带）。内置泛型 `list[str]`、`dict[str, int]`、`tuple[str, ...]`、`X | None`；类型别名与泛型用 PEP 695：`type PriceMap = dict[str, float]`、`def first[T](xs: list[T]) -> T`，不用 `TypeVar` / `Generic` / `Optional` / `List`。
- API 与计算结构放 `backend/common/types.py` 的 `TypedDict`，字段保持 **camelCase**（`operationType`、`stockType`），不用裸 dict 传来传去；固定取值用 `Literal`。编排/计算类继续 `@classmethod`，行情与缓存 store 继续模块级函数，见项目 skill「编码约定」，不要为了风格改成实例注入。
- `match` 适合分支分派时用；`enumerate`/`zip` 优于手动下标，两边必须等长时用 `zip(..., strict=True)`；`functools.cache`/`lru_cache` 处理纯函数缓存；分批切片用 `itertools.batched`，不手写步进切片循环。
- 上下文管理器（`with`）管理资源；不用裸 `except:`，异常要具体；改写异常时 `raise NewError(...) from e`，保留因果链。
- 时区常量用 `datetime.UTC`（替代 `timezone.utc`）；重写父类方法标 `@typing.override`；返回同类实例的类方法标 `Self`。业务时区仍是 `Asia/Shanghai`。
- **赋值与类型用当前语法，不绕一层旧写法**：
  - 海象运算符 `:=` 只在「算出来的值既要当条件、又要在分支里用」时用：`if not (cn_holding := [code for code in holding if not code.startswith("hk")]): return []`。单纯赋值仍写成独立一行。
  - 合并映射用 `|` / `|=`（`base | override`），不用 `{**base, **override}`。
  - 去前缀/后缀用 `removeprefix` / `removesuffix`，不用 `startswith` 再切片。
- **类型收窄、只读契约和拷贝用标准库，不手写等价物**：
  - 类型守卫用 `TypeIs`，正反分支都收窄。`TypeGuard` 只在否定分支故意不收窄时保留。
  - TypedDict 里调用方不得改写的字段标 `ReadOnly`，不用注释约定只读。
  - 类型参数确有默认类型时用 PEP 696：`def first[T = str](xs: list[T]) -> T`。没有真实默认类型就不要加。
  - 标记废弃用 `warnings.deprecated`，不用自造装饰器或只在注释里写 deprecated。
  - 复制并改字段用 `copy.replace(row, price=0.0)`，dataclass 与 namedtuple 都适用。
  - 整段路径对 glob 用 `Path.full_match("**/*.yaml")`；`Path.match("*.yaml")` 从右侧按片段匹配。
  - 复制或移动文件用 `Path.copy` / `Path.copy_into` / `Path.move` / `Path.move_into`，不用 `shutil.copy` / `shutil.move` 再包一层。
- **3.14 的注解、异常和模板按语言默认写法，不退回旧形式**：
  - 注解默认延迟求值。前向引用直接写类型名，不加引号，也不写 `from __future__ import annotations`（该 future 会把注解收成字符串，和 3.14 默认行为不一致）。运行时要读注解用 `annotationlib.get_annotations`，不要 `eval` 注解字符串。
  - 普通插值仍用 f-string。`t"..."` 得到的是 `string.templatelib.Template` 而不是 `str`，只在调用方要检查插值结构时用；日志、异常、SQL 不要换成 t-string。
  - 多个异常且不用 `as` 时省略括号：`except TimeoutError, ConnectionRefusedError:`。带 `as` 时必须加括号：`except (TimeoutError, ConnectionError) as exc`。
  - `finally` 里不用 `return` / `break` / `continue` 跳出该块（PEP 765，编译期 `SyntaxWarning`）。
- **数据处理优先用内置聚合，而不是手写循环累加**：
  - 聚合用 `sum()`/`max()`/`min()`/`any()`/`all()`/`len()`，配 `key=` 排序取极值：`max(rows, key=lambda r: r.amount)`，不要手写 `best = None; if x > best...`。
  - 归并/分组用 `functools.reduce`、`itertools.groupby`（先 `sorted` 再 group）、`collections.Counter`/`defaultdict`。
  - 一对多展开用嵌套推导式或 `itertools.chain.from_iterable`，不写双重循环 append。
  - 生成器表达式惰性求值，传给聚合函数时省去中间列表：`sum(r.amount for r in rows if r.active)`。
  - 排序统一 `sorted(key=...)`；多级排序用元组 key。金额比较与落库走现有 `common/money.py`，不在调用处再写一套四舍五入。

**TypeScript / React（Umi 4）**

版本写在 [stockManager/front/package.json](../../../stockManager/front/package.json)：`react` `^19.2`、`antd` `^6.5`、`@umijs/max` `4.7.30`、`typescript` `^5.9.3`、`engines.node` `>=20`，包管理器是 `utoo`。`tsconfig.json` 的 `target` / `lib` 为 `esnext`，`jsx` 为 `react-jsx`，因此 `satisfies`、`toSorted` 能过类型检查。browserslist 下限是 Chrome/Edge 110、Firefox 115、Safari/iOS 16：`toSorted` / `toReversed` / `with` / `at` 可用；`Object.groupBy` / `Map.groupBy` 低于这个下限，分组用 `reduce` 或 `Map`，不要靠打包器补 polyfill。

- `const` 优先、箭头函数、模板字符串、可选链 `?.` 与空值合并 `??`；`async/await` 而非 `.then` 链。
- 类型从使用处推导，避免冗余显式标注；导出对象形状优先 `interface` 或 `type`，联合字面量优于 `enum`。类型只导入用 `import type`。API 形状放 `src/services/typings.d.ts` 的 `API` 命名空间，与后端 camelCase 字段对齐，页面里不要再声明一份平行类型。
- 组件用函数组件，带 props 时标 `React.FC<Props>`，与现有页面一致。页面 `index.tsx` 默认导出页面组件。跨页状态放 `src/models/*.ts`（默认导出 hook，用 `useModel('name')` 取）；可复用逻辑放 `src/hooks/use*.ts` 或页面旁的 `use*.tsx`；纯计算放 `utils/` 或页面旁的 `*Stat.ts`，请求与 `setState` 不写进这些纯函数。
- 不用 `any`；确需逃逸时用 `unknown` + 收窄。不新增 `!` 非空断言，除非紧邻代码已经证明非空。
- **类型收窄与默认值用当前运算符，不手写等价样板**：
  - 既要校验形状、又要保留字面量类型时用 `satisfies`：`const colors = { up: 'var(--profit)' } satisfies Record<Direction, string>`，不用先标成宽类型再 `as`。固定字面量用 `as const`。
  - 缺省填充用 `??=`（只在 `null`/`undefined` 时赋值），已有值不要被空字符串覆盖时不用 `||=`。
  - `catch` 的错误不用就省略绑定：`catch { ... }`，不要 `catch (e)` 再闲置。
  - React 19：`ref` 当普通 prop 传，不为新组件再包 `forwardRef`。反馈走 `App.useApp()` 的 `modal` / `message` / `notification`，不调用 antd 静态方法。
- **数组/集合处理用高阶函数链，而不是命令式循环**：
  - 变换过滤用 `map`/`filter`/`flatMap`；查找判断用 `find`/`some`/`every`/`includes`，不要用 `filter(...)[0]`。
  - 分组、求和、建索引用 `reduce` 或 `Map`。构建 key→value 映射用 `Object.fromEntries(items.map(...))` / `new Map(items.map(...))`。
  - 去重用 `new Set`；不可变更新用 `toSorted`/`toReversed`/`with`/`at`，不直接 mutate 入参。
  - 派生数据放 `useMemo` 或 `*Stat.ts`，保持 filter → map → sort 的纯管道；副作用不混进中间步骤。
- 样式放同目录 `index.less`（变量在 `src/styles/variables.less`）。盈亏色与明暗主题沿用现有 token，见 [theme.md](../stockmanager-project/references/theme.md)，不在组件里另写一套颜色。

**通用**

- 使用语言/生态当前的主流写法，不用上一代惯例（如 Python 的 `%` 格式化、`typing.List`、`Optional[X]`、手写 `TypeVar`；JS 的 `var`、`function` 回调、`.then` 链）。
- 升级依赖带来的新 API 优先采用，但一次改动内保持风格统一。Ruff 只检查 isort（`[tool.ruff.lint] select = ["I"]`），格式与风格以本文件为准，不要借机全库重排。

## 3. 简练、优雅

- **先想清楚再写**：能用一段直白代码解决的，不引入设计模式、基类、回调参数或配置项。
- **禁止过度设计（YAGNI）**：不为「以后可能」预留参数、钩子、泛型化；抽象只服务当前需求。
- **早返回（early return）**：先处理边界与错误，主逻辑不留缩进金字塔；嵌套不超过 2–3 层。
- **声明式优于命令式**：让数据「变形」（map/filter/推导式/QuerySet 聚合）而不是手动循环拼装，除非有性能理由。
- **命名表意**：名字说清「是什么/做什么」，避免 `data2`、`handleClick1`、`tmp`、`flag`；函数名用动词，布尔用 `is_`/`has_`/`should_` 或 `isXxx`。
- **注释只写「为什么」**：代码已表达的「做什么」不重复注释；雪球口径、港股通双币、外部行情字段这类业务背景才值得留。
- **删比加好**：修改时优先考虑能否删掉代码达到目的；一行能表达清楚的不要拆成五行。

## 4. 规模控制

| 对象 | 上限 | 超限处理 |
|------|------|----------|
| 单文件 | 约 300 行 | 按职责拆成同目录子模块（领域文件优先扁平，复杂了再建子包） |
| 单函数 | 约 50 行 | 抽出内聚的私有函数或子步骤，命名即注释 |
| 单个 React 组件 | 约 250 行 | 计算抽 `*Stat.ts`，交互抽 `use*.ts(x)`，表格/弹窗拆子组件 |
| 函数参数 | ≤ 4 个 | 更多则收拢为参数对象 / TypedDict / props |
| 嵌套深度 | ≤ 3 层 | 用早返回、提取函数、卫语句压平 |

- 拆分标准是**职责单一**而非机械行数：一个函数做一件事，一个文件管一个领域。
- 新增代码使文件明显超出惯例规模时，应主动拆分，而不是继续追加。

## 5. 改动边界

- 只改与任务相关的代码；发现邻近问题可以修，但保持 diff 聚焦，不做无谓的顺手重排、重命名、重格式化。
- 触碰到的旧代码若违反本规范，鼓励顺手修正（小范围），但不发起大规模重写——那应当是独立任务。
- 新增功能先遵循项目现有结构（见 stockmanager-project skill 的「修改导航」），风格规范不 override 分层约定。

## 6. 测试代码

测试与业务代码遵守同一套规范（重复、现代风格、简练、规模），另有：

- **不留过时测试**：功能删除/重命名/行为变更时，对应测试同步删除或改写。API 契约（`json_response` 的 `status`/`message`/`data`、camelCase 字段、枚举）变更时，断言一并更新，不允许改生产代码迁就旧断言。
- **不留僵尸用例**：`skip`/`xfail` 必须带原因注释并有明确复活条件；注释掉的断言、永远为真的断言（如只断言 `is not None` 掩盖真实契约）视为死代码清除。
- **不镜像实现**：测试断言行为与契约，不把生产实现的算法复述一遍再比对结果。
- **复用测试基建**：后端造数走 `stockManager/tests/conftest.py`、`tests/helpers.py` 与 `tests/api/conftest.py`（内存 SQLite、LocMem 缓存，行情/汇率已 mock）。API 测试禁止打腾讯/新浪。前端测纯函数，与现有 `front/tests/` 一样直接 import `*Stat.ts`。同一文件内相似的造数抽模块级 helper。
- **命名表意**：后端 `test_buy_sets_hold_count_and_cost`，前端 `test('xirrAnnualized formats as percent', ...)`，说清场景和期望，避免 `test_1`、`test_new`。
- **位置与命令硬约束**见 [AGENTS.md](../../AGENTS.md) 与 [testing.md](../stockmanager-project/references/testing.md)：后端只放 `stockManager/tests/`（`unit/`、`api/`），前端只放 `stockManager/front/tests/`（镜像 `src/`，Jest 钉在 29.x）。禁止 `backend/**/test_*.py` 与 `front/src/**/*.test.ts`。

## 7. 提交前自检

- [ ] 没有复制出来的第二份实现；`console.log` / `print` 调试残留已清除
- [ ] 没有注释掉的代码块、未引用的死代码
- [ ] 没有为假设性需求预留的参数、分支、抽象
- [ ] 新代码用的是项目当前的风格（Python 3.14、React 19 + antd 6），不是从旧代码继承的过时写法
- [ ] 文件/函数规模在限额内，超限已拆分
- [ ] 测试与本次改动同步：无过时/僵尸用例，新功能随代码补了测试
- [ ] 测试已按 [AGENTS.md](../../AGENTS.md) 的「改动范围 → 命令」真正执行并通过
