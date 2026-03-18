---
name: publish-system
description: 使用 DevOps 发布系统 API 执行项目查询、构建、发布、任务状态/日志追踪、环境与集群切换、Nacos 配置导出/复制/批量改写。用户提到发布系统、构建发布、查看任务日志、命名空间项目筛选、切换发布环境或集群、Nacos 配置迁移时使用本技能。优先调用 scripts/devops_publish_ops.py，避免手写接口参数试错。
---

# Publish System

## 入口

脚本路径：

```bash
TOOL="/Users/hqy/.codex/skills/publish-system/scripts/devops_publish_ops.py"
python3 "$TOOL" <subcommand> [args]
```

环境变量（至少配置 `DEVOPS_BASE_URL` 与一种认证方式）：

```bash
export DEVOPS_BASE_URL="https://devops.example.com"
export DEVOPS_API_PREFIX="/api/v1"

# 三选一或组合
export DEVOPS_AUTH_HEADER="Authorization: Bearer <token>"
export DEVOPS_AUTH_COOKIE="sid=<cookie>"
export DEVOPS_BASIC_USER=""
export DEVOPS_BASIC_PASS=""
```

## 使用规则

- 先跑读操作确认输入，再执行写操作。
- 写操作优先先 dry-run（不带 `--apply`），确认后再 `--apply`。
- 发布任务后必须跟踪 `processID`：用 `process-status` + `process-logs`。
- 所有子命令输出 JSON，可直接保存到 `--output`。

## 常用子命令

### 1) 查询命名空间项目

```bash
python3 "$TOOL" namespace-projects --namespace oms
```

### 2) 查询项目关联环境

```bash
python3 "$TOOL" project-envs --namespace oms
# 或指定项目
python3 "$TOOL" project-envs --project-id 130 --project-id 131
```

### 3) 批量切换发布环境+集群

```bash
# 先预览
python3 "$TOOL" switch-env \
  --namespace oms \
  --from-env-id 11 \
  --to-env-id 15 \
  --to-env-name 深圳测试环境 \
  --to-env-type Testing \
  --from-cluster-id 34529 \
  --to-cluster-ids 34533

# 确认后执行
python3 "$TOOL" switch-env \
  --namespace oms \
  --from-env-id 11 \
  --to-env-id 15 \
  --to-env-name 深圳测试环境 \
  --to-env-type Testing \
  --from-cluster-id 34529 \
  --to-cluster-ids 34533 \
  --apply
```

### 4) 查询某项目 main 最新成功构建

```bash
python3 "$TOOL" latest-main-build --project-id 130 --deploy-type container
```

### 5) 触发构建

```bash
python3 "$TOOL" trigger-build --project-id 130 --branch-name 发布分支 --branch-value main --build-container
```

### 6) 用 main 最近构建批量发布（按命名空间）

```bash
# 先演练（不落库）
python3 "$TOOL" deploy-main-latest \
  --namespace oms \
  --env-id 15 \
  --deploy-type container \
  --safe-mode \
  --retry-without-safe-mode

# 正式执行
python3 "$TOOL" deploy-main-latest \
  --namespace oms \
  --env-id 15 \
  --deploy-type container \
  --safe-mode \
  --retry-without-safe-mode \
  --wait-seconds 60 \
  --apply
```

### 7) 查任务状态与日志

```bash
python3 "$TOOL" process-status --process-id <processID>
python3 "$TOOL" process-logs --process-id <processID> --tail 120
```

### 8) 导出 Nacos 配置

```bash
# 仅元数据
python3 "$TOOL" nacos-export --env-id gz-k8s-test --namespace-id gz-k8s-test

# 含 content
python3 "$TOOL" nacos-export --env-id gz-k8s-test --namespace-id gz-k8s-test --with-content
```

### 9) Nacos 复制（默认不覆盖）

```bash
python3 "$TOOL" nacos-copy \
  --src-env-id gz-k8s-test --src-namespace-id gz-k8s-test \
  --dst-env-id sz-test-k8s --dst-namespace-id sz-test-k8s

# 允许覆盖
python3 "$TOOL" nacos-copy \
  --src-env-id gz-k8s-test --src-namespace-id gz-k8s-test \
  --dst-env-id sz-test-k8s --dst-namespace-id sz-test-k8s \
  --overwrite
```

### 10) 批量改写 namespace_id 字段

```bash
# 预览
python3 "$TOOL" nacos-rewrite-namespace-id --env-id sz-test-k8s --namespace-id sz-test-k8s --value sz-test-k8s

# 落库
python3 "$TOOL" nacos-rewrite-namespace-id --env-id sz-test-k8s --namespace-id sz-test-k8s --value sz-test-k8s --apply
```

## 参考

- 命令配方：`references/recipes.md`
- 接口地图：`references/api-map.md`
- 请求体模板：`references/payload-schemas.md`
- 原始定义：`/Users/hqy/Data/project/go/devops-admin-server/docs/swagger.json`
