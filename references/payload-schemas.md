# 关键请求体模板

来源：`docs/swagger.json` definitions。

## service.ParamBuild

必填：无（但实际至少应传 `projectID` 与分支信息）。

```json
{
  "projectID": 123,
  "branchName": "main",
  "branchValue": "main",
  "buildServer": true,
  "buildContainer": true,
  "disableCache": false
}
```

## service.ParamDeploy

必填：`buildRecordID` `deployType` `deploys` `envID` `projectID`

`deploys` 元素（`service.Deploy`）必填：`clusterID`，其余按部署类型填写：
- 容器发布：`deployments`
- 服务器发布：`serverIDs`

```json
{
  "projectID": 123,
  "envID": 10,
  "buildRecordID": 456,
  "deployType": "container",
  "title": "release-2026-03-02",
  "safeMode": true,
  "deploys": [
    {
      "clusterID": 1,
      "deployments": ["api", "worker"]
    }
  ]
}
```

## service.ParamRollback

必填：`allInstance` `baseProcessID` `disableSha` `projectID` `versionProcessID` `versionSha`

```json
{
  "projectID": 123,
  "allInstance": true,
  "baseProcessID": "P202603021234",
  "versionProcessID": "P202603011122",
  "versionSha": "abc1234",
  "disableSha": true
}
```

## service.ParamKubeUpdateDeployment

用于 `/kube/control/deployment` 与 `/kube/control/deployment/replicas`。

```json
{
  "application": "devops-admin",
  "clusterID": 1,
  "namespace": "prod",
  "replicas": 4,
  "replicasOld": 2,
  "config": "...yaml or json payload..."
}
```
