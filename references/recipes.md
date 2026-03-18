# publish-system recipes

脚本路径：

```bash
TOOL="/Users/hqy/.codex/skills/publish-system/scripts/devops_publish_ops.py"
```

## A. oms 项目查看 + 环境查看

```bash
python3 "$TOOL" namespace-projects --namespace oms --output /tmp/oms_projects.json
python3 "$TOOL" project-envs --namespace oms --output /tmp/oms_project_envs.json
```

## B. 把某命名空间项目从环境 A 切到环境 B（含集群）

```bash
# dry-run
python3 "$TOOL" switch-env \
  --namespace oms \
  --from-env-id 11 \
  --to-env-id 15 \
  --to-env-name 深圳测试环境 \
  --to-env-type Testing \
  --from-cluster-id 34529 \
  --to-cluster-ids 34533 \
  --output /tmp/switch_env_preview.json

# apply
python3 "$TOOL" switch-env \
  --namespace oms \
  --from-env-id 11 \
  --to-env-id 15 \
  --to-env-name 深圳测试环境 \
  --to-env-type Testing \
  --from-cluster-id 34529 \
  --to-cluster-ids 34533 \
  --apply \
  --output /tmp/switch_env_apply.json
```

## C. 主分支最近构建发布到目标环境

```bash
# dry-run
python3 "$TOOL" deploy-main-latest \
  --namespace oms \
  --env-id 15 \
  --deploy-type container \
  --safe-mode \
  --retry-without-safe-mode \
  --output /tmp/deploy_preview.json

# apply + wait
python3 "$TOOL" deploy-main-latest \
  --namespace oms \
  --env-id 15 \
  --deploy-type container \
  --safe-mode \
  --retry-without-safe-mode \
  --wait-seconds 90 \
  --apply \
  --output /tmp/deploy_apply.json
```

## D. 按 processID 查看状态与日志

```bash
python3 "$TOOL" process-status --process-id deploy-xxx --output /tmp/process_status.json
python3 "$TOOL" process-logs --process-id deploy-xxx --tail 150 --output /tmp/process_logs.json
```

## E. Nacos 配置导出/复制/改写

```bash
# 导出（含 content）
python3 "$TOOL" nacos-export --env-id gz-k8s-test --namespace-id gz-k8s-test --with-content --output /tmp/nacos_export.json

# 复制（不覆盖）
python3 "$TOOL" nacos-copy \
  --src-env-id gz-k8s-test --src-namespace-id gz-k8s-test \
  --dst-env-id sz-test-k8s --dst-namespace-id sz-test-k8s \
  --output /tmp/nacos_copy.json

# 批量改 namespace_id（dry-run -> apply）
python3 "$TOOL" nacos-rewrite-namespace-id --env-id sz-test-k8s --namespace-id sz-test-k8s --value sz-test-k8s --output /tmp/nacos_rewrite_preview.json
python3 "$TOOL" nacos-rewrite-namespace-id --env-id sz-test-k8s --namespace-id sz-test-k8s --value sz-test-k8s --apply --output /tmp/nacos_rewrite_apply.json
```
