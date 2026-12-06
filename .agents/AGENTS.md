# Agent 约定

给 AI 看的仓库约定与技能都在 **`.agents/`**（不要写到仓库根）。本文件是完成标准，项目细节在 `skills/stockmanager-project/SKILL.md`，代码风格在 `skills/code-style/SKILL.md`，测试细节在 `skills/stockmanager-project/references/testing.md`。

## 完成标准

- 改动 `stockManager/backend/**`、`stockManager/front/src/**` 或任一 `tests/` 目录后，**必须真正执行**对应测试命令（见下表），不能只提示用户去跑。失败则修到全绿再收工。没跑测试不得声称完成。
- 前后端都改动、或动了 API 契约（`json_response` 的 `status` / `message` / `data`、camelCase 字段、枚举）时，必须 `./scripts/test.sh` 全量。
- 纯文档、注释、`.agents/`、`docker/`、README 改动可跳过。
- 新增功能必须随代码补测试；修 bug 先补能复现的回归用例。

## 改动范围 → 命令

在**仓库根**执行：

| 改动 | 命令 |
|------|------|
| `stockManager/backend/**`、`stockManager/tests/**` | `.venv/bin/python -m pytest` |
| `stockManager/front/src/**`、`stockManager/front/tests/**` | `cd stockManager/front && ut run test` |
| 前后端都动 / API 契约 / 提交前 | `./scripts/test.sh` |

结束前若工作树里已有上述路径的改动，可跑 `./scripts/test.sh --if-dirty`（无匹配改动时脚本自己退出）。不要创建 `.agents/skip-test-loop` 来跳过本次任务。

## 测试位置（硬性约束）

- 后端测试只允许放 `stockManager/tests/`（`unit/`、`api/`），禁止写进 `backend/`。
- 前端测试只允许放 `stockManager/front/tests/`（镜像 `src/`），禁止把 `*.test.ts` 放进 `src/`。
- API 测试禁止打腾讯 / 新浪。前端 Jest 钉在 29.x，不要升到 Jest 30。

没有 GitHub Actions，回归靠完成前主动跑测试（全绿才算完成）。
