# 发布系统 API 地图

来源：`docs/swagger.json`（basePath: `/api/v1`）。

## 发布主线

| 方法 | 路径 | 说明 | operationId | 常用参数 |
|---|---|---|---|---|
| GET | `/gitlab/branches` | 列出符合规则的项目分支 | `GET:gitlab/branches` | `projectID, ruleType, ruleVal` |
| GET | `/gitlab/commits` | 列出项目分支提交 | `GET:gitlab/commits` | `projectID, ruleType, ruleVal` |
| GET | `/gitlab/groups` | 列出项目组 | `GET:gitlab/groups` | `-` |
| GET | `/gitlab/oauth2/config` | 获取Oauth配置 | `GET:gitlab/oauth2/config` | `-` |
| GET | `/gitlab/project` | 根据ID获取项目 | `GET:gitlab/project` | `groupID` |
| GET | `/gitlab/project/compare` | 对比项目版本内容 | `GET:gitlab/project/compare` | `fromSha, projectID, toSha` |
| GET | `/gitlab/projects` | 列出项目组内项目 | `GET:gitlab/projects` | `groupID` |
| GET | `/gitlab/tags` | 列出项目Tags | `GET:gitlab/tags` | `projectID, ruleType, ruleVal` |
| GET | `/projects` | 获取项目列表(我的) | `GET:projects` | `gitlabProjectIds, namespaceID, starredOnly` |
| POST | `/projects` | 更新项目 | `POST:projects` | `body:core.FormProject` |
| DELETE | `/projects` | 删除项目(我的) | `DELETE:projects` | `-` |
| GET | `/projects/admin` | 获取项目列表(管理员) | `GET:projects/admin` | `gitlabProjectIds, namespaceID, starredOnly` |
| POST | `/projects/build` | 用户手动构建 | `POST:projects/build` | `body:service.ParamBuild` |
| GET | `/projects/build_records` | 获取构建记录列表 | `GET:projects/build_records` | `branchName, deployType, projectID, status` |
| GET | `/projects/build_records/deploy` | 获取部署可选构建记录列表 | `GET:projects/build_records/deploy` | `branchName, deployType, projectID, status` |
| POST | `/projects/build_records/disable` | 禁用部署记录 | `POST:projects/build_records/disable` | `body:service.QueryBuildRecord` |
| POST | `/projects/deploy` | 用户手动部署 | `POST:projects/deploy` | `body:service.ParamDeploy` |
| GET | `/projects/deploy_records` | 获取部署记录列表 | `GET:projects/deploy_records` | `branchName, deployType, deployment, diffVersion, envID, envType, processID, projectID, serverID, status` |
| GET | `/projects/deploy_records/detail` | 获取部署记录细节 | `GET:projects/deploy_records/detail` | `branchName, deployType, deployment, diffVersion, envID, envType, processID, projectID, serverID, status` |
| GET | `/projects/deploy_records/detail/project` | 获取项目环境部署记录详情 | `GET:projects/deploy_records/detail/project` | `branchName, deployType, deployment, diffVersion, envID, envType, processID, projectID, serverID, status` |
| GET | `/projects/deploy_records/env/rollback` | 获取环境可回滚版本部署记录 | `GET:projects/deploy_records/env/rollback` | `-` |
| GET | `/projects/deploy_records/envs` | 获取环境部署记录列表 | `GET:projects/deploy_records/envs` | `branchName, deployType, deployment, diffVersion, envID, envType, processID, projectID, serverID, status` |
| GET | `/projects/deploy_records/instances` | 获取环境实例部署记录列表 | `GET:projects/deploy_records/instances` | `branchName, deployType, deployment, diffVersion, envID, envType, processID, projectID, serverID, status` |
| POST | `/projects/namespace` | 更新命名空间 | `POST:projects/namespace` | `body:service.FormNamespace` |
| DELETE | `/projects/namespace` | 删除命名空间 | `DELETE:projects/namespace` | `id` |
| GET | `/projects/namespace/user_group` | 获取命名空间用户组 | `GET:projects/namespace/user_group` | `-` |
| POST | `/projects/namespace/user_group` | 更新命名空间用户组权限 | `POST:projects/namespace/user_group` | `body:service.FormUserGroupNamespaceRef` |
| GET | `/projects/namespaces` | 获取命名空间列表 | `GET:projects/namespaces` | `-` |
| POST | `/projects/process/cancel` | 取消任务 | `POST:projects/process/cancel` | `body:service.QueryProcessQueue` |
| GET | `/projects/process/deploy/containers` | 获取任务部署任务详情 | `GET:projects/process/deploy/containers` | `processID, projectID, status, triggerType, type` |
| GET | `/projects/process/list` | 获取任务队列列表 | `GET:projects/process/list` | `processID, projectID, status, triggerType, type` |
| POST | `/projects/process/reset` | 重设任务 | `POST:projects/process/reset` | `body:service.ParamProcessReset` |
| GET | `/projects/ref/clusters` | 获取集群关联项目 | `GET:projects/ref/clusters` | `clusterID, projectID` |
| POST | `/projects/ref/clusters/remove` | 解除集群项目关联 | `POST:projects/ref/clusters/remove` | `body:service.QueryClusterRefProjects` |
| POST | `/projects/rollback` | 回滚部署 | `POST:projects/rollback` | `body:service.ParamRollback` |
| GET | `/projects/sha/compare` | 对比项目SHA | `GET:projects/sha/compare` | `-` |
| POST | `/projects/star` | 关注项目 | `POST:projects/star` | `body:service.FormStarProject` |
| POST | `/projects/template` | 编辑ProjectTemplate | `POST:projects/template` | `body:service.FormProjectTemplate` |
| DELETE | `/projects/template` | 删除ProjectTemplate | `DELETE:projects/template` | `-` |
| GET | `/projects/template/empty` | 空白项目模板 | `GET:projects/template/empty` | `-` |
| GET | `/projects/templates` | 获取ProjectTemplate列表 | `GET:projects/templates` | `-` |
| GET | `/projects/user_group/namespace` | 获取用户组命名空间 | `GET:projects/user_group/namespace` | `-` |
| POST | `/projects/user_group/namespace` | 更新用户组命名空间权限 | `POST:projects/user_group/namespace` | `body:service.FormNamespaceUserGroupRef` |

## 运行时与资源

| 方法 | 路径 | 说明 | operationId | 常用参数 |
|---|---|---|---|---|
| POST | `/kube/control/deployment` | 更新Deployment配置 | `POST:kube/control/deployment` | `body:service.ParamKubeUpdateDeployment` |
| DELETE | `/kube/control/deployment` | 删除Deployment | `DELETE:kube/control/deployment` | `application, clusterID, deployment, ingress, namespace, service` |
| POST | `/kube/control/deployment/replicas` | 更新Deployment副本数量 | `POST:kube/control/deployment/replicas` | `body:service.ParamKubeUpdateDeployment` |
| DELETE | `/kube/control/ingress` | 删除Ingress | `DELETE:kube/control/ingress` | `application, clusterID, deployment, ingress, namespace, service` |
| GET | `/kube/control/pods/ssh/login` | 容器SSH登录 | `GET:kube/control/pods/ssh/login` | `-` |
| DELETE | `/kube/control/service` | 删除Service | `DELETE:kube/control/service` | `application, clusterID, deployment, ingress, namespace, service` |
| GET | `/kube/query/configMaps` | 获取ConfigMap信息 | `GET:kube/query/configMaps` | `-` |
| GET | `/kube/query/deployments` | 获取Deployment信息 | `GET:kube/query/deployments` | `-` |
| GET | `/kube/query/events` | 获取Pods event 信息 | `GET:kube/query/events` | `-` |
| GET | `/kube/query/ingress` | 获取路由信息 | `GET:kube/query/ingress` | `-` |
| GET | `/kube/query/namespaces` | 获取命名空间信息 | `GET:kube/query/namespaces` | `-` |
| GET | `/kube/query/nodes` | 获取节点信息 | `GET:kube/query/nodes` | `-` |
| GET | `/kube/query/pods` | 获取Deployment信息 | `GET:kube/query/pods` | `-` |
| GET | `/kube/query/pods/logs` | 获取Deployment信息 | `GET:kube/query/pods/logs` | `clusterID, container, line, namespace, pod, timestamp` |
| GET | `/kube/query/replicaSets` | 获取历史版本信息 | `GET:kube/query/replicaSets` | `-` |
| GET | `/kube/query/services` | 获取服务信息 | `GET:kube/query/services` | `-` |
| GET | `/resource/clusters` | 获取集群列表 | `GET:resource/clusters` | `-` |
| POST | `/resource/container_cluster` | 编辑容器集群 | `POST:resource/container_cluster` | `body:service.FormContainerCluster` |
| DELETE | `/resource/container_cluster` | 删除容器集群 | `DELETE:resource/container_cluster` | `-` |
| GET | `/resource/container_clusters` | 获取容器集群列表 | `GET:resource/container_clusters` | `clusterIDs, envID, status` |
| POST | `/resource/env` | 编辑环境 | `POST:resource/env` | `body:service.FormEnv` |
| DELETE | `/resource/env` | 删除环境 | `DELETE:resource/env` | `-` |
| GET | `/resource/envs` | 获取环境 | `GET:resource/envs` | `deployType, envType` |
| POST | `/resource/images_repo` | 编辑容器镜像仓库 | `POST:resource/images_repo` | `body:service.FormImagesRepo` |
| DELETE | `/resource/images_repo` | 删除容器镜像仓库 | `DELETE:resource/images_repo` | `-` |
| GET | `/resource/images_repos` | 获取容器镜像仓库列表 | `GET:resource/images_repos` | `-` |
| POST | `/resource/metadata` | 编辑资源元数据 覆盖更新 | `POST:resource/metadata` | `body:service.FormMetadata` |
| GET | `/resource/metadata/list` | 获取资源元数据信息 | `GET:resource/metadata/list` | `resourceID, type` |
| GET | `/resource/secret` | 获取密钥内容 | `GET:resource/secret` | `type` |
| POST | `/resource/secret` | 编辑密钥 | `POST:resource/secret` | `body:service.FormSecret` |
| DELETE | `/resource/secret` | 删除密钥 | `DELETE:resource/secret` | `-` |
| GET | `/resource/secrets` | 获取密钥列表 | `GET:resource/secrets` | `type` |
| POST | `/resource/server` | 编辑服务器 | `POST:resource/server` | `body:service.FormServer` |
| DELETE | `/resource/server` | 删除服务器 | `DELETE:resource/server` | `-` |
| GET | `/resource/server/ssh` | 服务器SSH登录 | `GET:resource/server/ssh` | `-` |
| POST | `/resource/server_cluster` | 编辑服务器组 | `POST:resource/server_cluster` | `body:service.FormServerCluster` |
| DELETE | `/resource/server_cluster` | 删除服务器集群 | `DELETE:resource/server_cluster` | `-` |
| GET | `/resource/server_clusters` | 获取服务器组列表 | `GET:resource/server_clusters` | `clusterIDs, envID, status` |
| GET | `/resource/servers` | 获取服务器 | `GET:resource/servers` | `clusterID, hostNames, localIPs, relatedClusterIDs, status` |
| POST | `/resource/sync` | 手动同步资源 | `POST:resource/sync` | `-` |
| POST | `/resource/webhook` | 编辑webhook | `POST:resource/webhook` | `body:service.FormWebhook` |
| DELETE | `/resource/webhook` | 删除webhook | `DELETE:resource/webhook` | `-` |
| GET | `/resource/webhooks` | 获取webhook列表 | `GET:resource/webhooks` | `type` |
