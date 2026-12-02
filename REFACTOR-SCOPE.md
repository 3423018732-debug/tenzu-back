# REFACTOR-SCOPE —— BlockNote 转换桥接重构范围说明

> 本文档仅描述重构范围与契约测试方案，**不修改任何业务源码**。
> 目标组件：`src/stories/stories/services/blocknote.py`

## 1. 目标与约束

对 `BlockNoteConverter`（Django/Python 侧）与 `src/scripts/convert_blocknote.mjs`（Node.js 侧）
这一跨语言子进程桥接进行**行为保持（behavior-preserving）重构**：

- 保持现有转换行为与返回结果**完全一致**（见第 4 节契约）。
- 仅增强可测试性、错误路径覆盖与资源边界治理，不改变对外语义。
- 不新增功能、不改动数据库 schema、不改动序列化格式。

关联制品与编号（结构化真相源）：

| 制品 | 引用编号 |
|------|----------|
| `repo-inventory.yaml` | `repo:repo-inventory`；命令 `command:pytest`（`id: command:pytest`）；证据 `ev:inv-src-tree` |
| `architecture.yaml` | `repo:architecture`；组件 `component:services`、`component:commons`；流程 `flow:collaboration-edit`；副作用边界 `se-boundary:event-publish` |

> `blocknote.py` 位于服务层（`component:services`），并依赖 `commons` 的通用工具；
> 其产物（Yjs 二进制）服务于协作流程 `flow:collaboration-edit`（pycrdt 消费端）。

## 2. 重构范围（In Scope）

以下内容允许重构：

| 项目 | 说明 |
|------|------|
| `BlockNoteConverter` 类内部结构 | 拆分 `convert()` 的读写循环、异常映射、子进程生命周期管理，提升可读性 |
| 异常映射 | 明确 `BlockNoteScriptError`、`BlockNoteEmptyOutputError`、`BrokenPipeError`、`asyncio.TimeoutError` 的触发与语义，保持异常类型不变 |
| 子进程生命周期 | `close_process()` 的终止/超时/清理逻辑，仅内部实现可调整 |
| 常量与配置 | `TIMEOUT`、`--max-old-space-size` 等参数可提取为配置，但**默认值保持不变** |
| 测试辅助 | 为错误路径引入可注入的桩（如模拟进程 I/O），**不影响生产代码调用方** |

## 3. 不修改的内容（Out of Scope）

以下内容**禁止修改**：

- **对外返回签名**：`convert()` 必须仍返回 `tuple[str, bytes, str | None]`
  （`object_id_str`, `binary_yjs_data`, `json_block_data`）。
- **JSONL 线协议**：stdin 输入 `orjson.dumps({"id", "content"}) + "\n"`；
  stdout 输出 `object_id:hex_yjs_data[:block_hex_data]` 的格式。
- **异常类型与语义**：`BlockNoteScriptError`、`BlockNoteEmptyOutputError` 及其触发条件。
- **`src/scripts/convert_blocknote.mjs`**：Node.js 侧的转换算法、`@blocknote/server-util` 依赖版本。
- **迁移逻辑**：`src/stories/stories/migrations/_data.py`（`migrate_story_in_batches`）不改动，仅作为消费方受契约保护。
- **数据库 schema / 序列化格式**：`description`、`description_binary` 字段含义。
- **其他业务代码**：`stories` 服务层以外的任何模块。

## 4. 契约测试方案

> 以现有 `src/tests/stories/stories/test_service_blocknote.py` 的断言为基线，补齐三类契约。

### 4.1 正常转换（满足：`test_convert_blocks_data` / `test_convert_html_data` / `test_convert_markdown_data`）

| # | 输入 | 期望返回 | 断言 |
|---|------|----------|------|
| C1 | `format=None`，BlockNote JSON 字符串 | `(id="0", bytes, None)` | `binary_data` 为 `bytes` 且非空；`json_block_data is None` |
| C2 | `format="html"`，HTML 字符串 | `(id="0", bytes, json_str)` | `json_block_data` 可被 `orjson.loads` 解析，非空 |
| C3 | `format="md"`，Markdown 字符串 | `(id="0", bytes, json_str)` | 同上 |
| C4 | 关闭上下文后 | 进程已退出 | `converter._process.returncode is not None` |

**契约要点**：三种模式均须保持 `string_id == 传入 id`、`binary_data` 为 bytes、
`json_block_data` 在 `source_format is None` 时为 `None`，否则为可解析 JSON 字符串。

### 4.2 空内容（新增契约）

| # | 输入 | 期望行为 |
|---|------|----------|
| C5 | `content=""`（空字符串，`source_format=None`）| 不崩溃；返回 `(id, bytes, None)` 且 `binary_data` 为空 `bytes` 或触发 `BlockNoteEmptyOutputError`（以当前实现为准，需在重构前用基线测试锁定真实行为）|
| C6 | `source_format="html"`，`content="<p></p>"` | 返回可解析的空结构 JSON，不抛异常 |

> 说明：现有测试未覆盖空输入，重构前需**先补一条基线契约测试**，
> 记录当前真实行为，作为"保持一致"的判据，避免重构后漂移。

### 4.3 转换失败（新增契约，行为保持）

| # | 场景 | 期望异常/行为 |
|---|------|--------------|
| C7 | Node 脚本返回 `ERROR` / `EMPTY` 哨兵 | 抛出 `BlockNoteScriptError`（stderr 作为详情）|
| C8 | Node 进程 stdout 无输出（提前退出）| 抛出 `BlockNoteEmptyOutputError` |
| C9 | 写入 stdin 时管道断裂 | 抛出 `RuntimeError`（含 "Broken pipe" 与 stderr）|
| C10 | 读/写超时（> 5s）| 进程被 `kill` 并抛出 `RuntimeError`，且无僵尸进程残留 |
| C11 | 任意异常路径退出上下文 | `__aexit__` 清理进程，无残留输出（`close_process` 返回空）|

**契约要点**：异常类型、触发条件、进程清理行为均须与重构前一致；
错误消息中的关键令牌（如 `"Broken pipe"`、`"Error:"`）保持不变，供上层依赖。

## 5. 验证方式（引用制品）

- 运行 `command:pytest`（`./manage.py` 环境 / `docker compose exec tenzu-back pytest`）：
  必须保持全量通过（基线为 `1563 passed`，见 `validation-baseline.yaml` 的 `ev:val-baseline-final-log`）。
- 新增契约测试需通过 `src/pytest.ini` 的 asyncio 配置（`asyncio_mode=auto`）。
- 回归重点：`se-boundary:event-publish` 与 `flow:collaboration-edit` 依赖的 Yjs 二进制
  不得因重构而改变字节级含义（跨运行时可容忍过程差异，但**语义等价**）。

## 6. 边界与剩余事项

- 本阶段**仅产出范围说明**，不落地任何代码改动。
- 第 4.2/4.3 节的"新增契约测试"需在重构实施前以**基线测试**形式固化当前行为。
- 涉及 `src/scripts` 的 Node 依赖与 CI `npm ci` 步骤不在本范围（见 `repo-inventory.yaml` 的 `command:*` 与 `ev:inv-ci`）。
