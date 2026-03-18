#!/usr/bin/env python3
"""DevOps publish-system helper operations.

This script centralizes repetitive publish-system workflows and exposes
parameterized subcommands so callers only provide inputs.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple


class DevopsError(Exception):
    pass


def _shell_env(name: str) -> str:
    proc = subprocess.run(
        ["zsh", "-lic", f"echo -n ${name}"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return ""
    return (proc.stdout or "").strip()


def _get_env(name: str, default: str = "") -> str:
    val = os.environ.get(name)
    if val:
        return val
    val = _shell_env(name)
    if val:
        return val
    return default


def _clean_tips_string(v: Any) -> str:
    if isinstance(v, dict):
        return str(v.get("content") or "")
    if v is None:
        return ""
    return str(v)


def _extract_list_total(data: Any) -> Tuple[List[Dict[str, Any]], int]:
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)], len(data)

    if isinstance(data, dict):
        if isinstance(data.get("data"), list):
            rows = [x for x in data.get("data") if isinstance(x, dict)]
            total = data.get("total")
            if not isinstance(total, int):
                total = len(rows)
            return rows, total

        if isinstance(data.get("list"), list):
            rows = [x for x in data.get("list") if isinstance(x, dict)]
            total = data.get("total")
            if not isinstance(total, int):
                total = len(rows)
            return rows, total

    return [], 0


def _parse_iso_time(ts: str) -> datetime:
    if not ts:
        return datetime.min
    try:
        return datetime.fromisoformat(ts)
    except Exception:
        return datetime.min


@dataclass
class DevopsClient:
    base_url: str
    api_prefix: str
    auth_header: str
    auth_cookie: str
    basic_user: str
    basic_pass: str
    timeout: int = 40

    @classmethod
    def from_env(cls) -> "DevopsClient":
        base_url = _get_env("DEVOPS_BASE_URL")
        api_prefix = _get_env("DEVOPS_API_PREFIX", "/api/v1")
        if not base_url:
            raise DevopsError("missing DEVOPS_BASE_URL")

        return cls(
            base_url=base_url.rstrip("/"),
            api_prefix=api_prefix if api_prefix.startswith("/") else f"/{api_prefix}",
            auth_header=_get_env("DEVOPS_AUTH_HEADER"),
            auth_cookie=_get_env("DEVOPS_AUTH_COOKIE"),
            basic_user=_get_env("DEVOPS_BASIC_USER"),
            basic_pass=_get_env("DEVOPS_BASIC_PASS"),
        )

    @property
    def base(self) -> str:
        return f"{self.base_url}{self.api_prefix}"

    def _headers(self, json_body: bool = False) -> Dict[str, str]:
        headers: Dict[str, str] = {"User-Agent": "codex-devops-publish-system"}

        if self.auth_header:
            if ":" in self.auth_header:
                k, v = self.auth_header.split(":", 1)
                headers[k.strip()] = v.strip()
            else:
                headers["Authorization"] = self.auth_header.strip()

        if self.auth_cookie:
            headers["Cookie"] = self.auth_cookie

        if self.basic_user:
            token = base64.b64encode(f"{self.basic_user}:{self.basic_pass}".encode("utf-8")).decode("utf-8")
            headers["Authorization"] = f"Basic {token}"

        if json_body:
            headers["Content-Type"] = "application/json"

        return headers

    def request(self, path: str, method: str = "GET", params: Optional[Dict[str, Any]] = None, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = f"{self.base}{path}"
        if params:
            url += "?" + urllib.parse.urlencode(params, doseq=True)

        data = None
        headers = self._headers(json_body=body is not None)
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")

        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        ctx = ssl.create_default_context()

        try:
            with urllib.request.urlopen(req, context=ctx, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            text = e.read().decode("utf-8", errors="ignore")
            raise DevopsError(f"HTTP {e.code} {method} {path}: {text}") from e
        except Exception as e:
            raise DevopsError(f"request failed {method} {path}: {e}") from e

        try:
            payload = json.loads(raw)
        except Exception:
            raise DevopsError(f"non-json response for {method} {path}: {raw[:500]}")

        return payload

    def expect_ok(self, payload: Dict[str, Any], hint: str = "") -> Any:
        code = payload.get("code")
        if code not in (None, 0):
            raise DevopsError(f"api error {hint}: {json.dumps(payload, ensure_ascii=False)}")
        return payload.get("data")

    def paginate(self, path: str, params: Dict[str, Any], page_size: int = 20, max_pages: int = 200) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        page_no = 0
        while page_no < max_pages:
            q = dict(params)
            q["pageNo"] = page_no
            q["pageSize"] = page_size
            payload = self.request(path, "GET", params=q)
            data = self.expect_ok(payload, hint=path)
            cur_rows, total = _extract_list_total(data)
            if not cur_rows:
                break
            rows.extend(cur_rows)
            if len(cur_rows) < page_size:
                break
            if total and len(rows) >= total:
                break
            page_no += 1
        return rows


def get_namespaces(client: DevopsClient) -> List[Dict[str, Any]]:
    payload = client.request("/projects/namespaces", "GET")
    data = client.expect_ok(payload, hint="/projects/namespaces")
    rows, _ = _extract_list_total(data)
    return rows


def find_namespace(namespaces: List[Dict[str, Any]], namespace: str) -> List[Dict[str, Any]]:
    target = namespace.lower()
    ret = []
    for ns in namespaces:
        name = str(ns.get("name") or "")
        if name.lower() == target:
            ret.append(ns)
    return ret


def list_namespace_projects(client: DevopsClient, namespace: str, admin: bool = True) -> Dict[str, Any]:
    namespaces = get_namespaces(client)
    matches = find_namespace(namespaces, namespace)

    out: Dict[str, Any] = {
        "base": client.base,
        "namespace": namespace,
        "namespaceMatches": matches,
        "projectCount": 0,
        "projects": [],
    }

    if not matches:
        return out

    projects: List[Dict[str, Any]] = []
    endpoint = "/projects/admin" if admin else "/projects"
    for ns in matches:
        ns_id = ns.get("id")
        if ns_id is None:
            continue
        rows = client.paginate(endpoint, {"namespaceID": ns_id}, page_size=20)
        for row in rows:
            projects.append(
                {
                    "id": row.get("id"),
                    "projectID": row.get("projectID"),
                    "name": _clean_tips_string(row.get("name")),
                    "namespace": row.get("namespace") or ns.get("name"),
                    "namespaceID": row.get("namespaceID") or ns_id,
                    "deployType": _clean_tips_string(row.get("deployType")),
                }
            )

    uniq: Dict[Any, Dict[str, Any]] = {}
    for p in projects:
        k = p.get("id") or p.get("projectID") or p.get("name")
        uniq[k] = p

    out["projects"] = sorted(uniq.values(), key=lambda x: (str(x.get("name") or ""), str(x.get("projectID") or "")))
    out["projectCount"] = len(out["projects"])
    return out


def get_project_detail(client: DevopsClient, project_id: int) -> Dict[str, Any]:
    payload = client.request("/projects/detail", "GET", params={"id": project_id})
    data = client.expect_ok(payload, hint="/projects/detail")
    if not isinstance(data, dict):
        raise DevopsError(f"invalid projects/detail for id={project_id}")
    return data


def get_project_env_summary(detail: Dict[str, Any]) -> List[Dict[str, Any]]:
    deploy = (detail.get("deploy") or {})
    rows: List[Dict[str, Any]] = []

    for source in ("server", "container"):
        envs = ((deploy.get(source) or {}).get("envs") or [])
        for env in envs:
            if not isinstance(env, dict):
                continue
            rows.append(
                {
                    "source": source,
                    "envID": env.get("envID"),
                    "envName": env.get("name"),
                    "envType": env.get("envType"),
                    "relatedClusterIDs": env.get("relatedClusterIDs") or [],
                    "deployOnBuildClusterIDs": env.get("deployOnBuildClusterIDs") or [],
                    "disabled": bool(env.get("disabled")),
                }
            )

    # dedupe by envID+envName
    merged: Dict[Tuple[Any, Any], Dict[str, Any]] = {}
    for r in rows:
        key = (r.get("envID"), r.get("envName"))
        cur = merged.get(key)
        if not cur:
            merged[key] = {
                "envID": r.get("envID"),
                "envName": r.get("envName"),
                "envType": r.get("envType"),
                "sources": [r.get("source")],
                "relatedClusterIDs": sorted(set(r.get("relatedClusterIDs") or [])),
                "deployOnBuildClusterIDs": sorted(set(r.get("deployOnBuildClusterIDs") or [])),
                "disabled": r.get("disabled"),
            }
        else:
            src = r.get("source")
            if src not in cur["sources"]:
                cur["sources"].append(src)
            cur["relatedClusterIDs"] = sorted(set(cur["relatedClusterIDs"] + (r.get("relatedClusterIDs") or [])))
            cur["deployOnBuildClusterIDs"] = sorted(set(cur["deployOnBuildClusterIDs"] + (r.get("deployOnBuildClusterIDs") or [])))
            cur["disabled"] = bool(cur["disabled"]) and bool(r.get("disabled"))

    return sorted(merged.values(), key=lambda x: (str(x.get("envID")), str(x.get("envName"))))


def list_build_records(client: DevopsClient, project_id: int, deploy_type: str = "container") -> List[Dict[str, Any]]:
    return client.paginate(
        "/projects/build_records",
        params={"projectID": project_id, "deployType": deploy_type},
        page_size=20,
    )


def latest_main_build(records: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    candidates = [
        r
        for r in records
        if str(r.get("status")) == "2" and str(r.get("branchValue") or "") == "main"
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda x: _parse_iso_time(str(x.get("createTime") or "")), reverse=True)
    return candidates[0]


def process_deploy_status(client: DevopsClient, process_id: str) -> Dict[str, Any]:
    process_payload = client.request("/projects/process/list", "GET", params={"processID": process_id, "pageNo": 0, "pageSize": 20})
    process_data = client.expect_ok(process_payload, hint="/projects/process/list")

    detail_payload = client.request(
        "/projects/deploy_records/detail",
        "GET",
        params={"processID": process_id, "pageNo": 0, "pageSize": 20},
    )
    detail_data = client.expect_ok(detail_payload, hint="/projects/deploy_records/detail")

    detail_rows = detail_data if isinstance(detail_data, list) else []
    detail_statuses = sorted({x.get("status") for x in detail_rows if isinstance(x, dict)})

    process_rows, _ = _extract_list_total(process_data)
    process_statuses = sorted({x.get("status") for x in process_rows if isinstance(x, dict)})

    return {
        "processID": process_id,
        "processStatuses": process_statuses,
        "deployRecordStatuses": detail_statuses,
        "processList": process_rows,
        "deployDetails": detail_rows,
    }


def process_logs(client: DevopsClient, process_id: str, offset: int = 0, tail: int = 80) -> Dict[str, Any]:
    payload = client.request("/logs/process", "GET", params={"processID": process_id, "offset": offset})
    data = client.expect_ok(payload, hint="/logs/process")
    rows = data if isinstance(data, list) else []
    if tail > 0:
        rows = rows[-tail:]
    return {
        "processID": process_id,
        "count": len(rows),
        "logs": rows,
    }


def _replace_namespace_id_content(content: str, value: str) -> Tuple[str, int, bool]:
    original = content
    replaced = 0
    lines = content.splitlines()
    out_lines: List[str] = []

    json_key_pat = re.compile(r'^\s*"namespace_id"\s*:')
    line_pat = re.compile(r'^(\s*namespace_id\s*)([:=])(\s*)(.*?)(\s*(?:#.*)?)$')

    for line in lines:
        if json_key_pat.match(line):
            indent = re.match(r"^(\s*)", line).group(1)  # type: ignore[union-attr]
            out_lines.append(f'{indent}"namespace_id": "{value}",')
            replaced += 1
            continue

        m = line_pat.match(line)
        if m:
            left, sep, ws, rhs, comment = m.groups()
            rhs = rhs.strip()
            if rhs.startswith('"') and rhs.endswith('"') and len(rhs) >= 2:
                new_rhs = f'"{value}"'
            elif rhs.startswith("'") and rhs.endswith("'") and len(rhs) >= 2:
                new_rhs = f"'{value}'"
            else:
                new_rhs = value
            out_lines.append(f"{left}{sep}{ws}{new_rhs}{comment}")
            replaced += 1
            continue

        out_lines.append(line)

    new_content = "\n".join(out_lines)
    changed = new_content != original
    return new_content, replaced, changed


def cmd_namespace_projects(args: argparse.Namespace, client: DevopsClient) -> Dict[str, Any]:
    return list_namespace_projects(client, namespace=args.namespace, admin=(not args.mine_only))


def cmd_project_envs(args: argparse.Namespace, client: DevopsClient) -> Dict[str, Any]:
    ids = list(args.project_ids or [])
    from_namespace: Dict[str, Any] = {}
    if args.namespace:
        ns = list_namespace_projects(client, args.namespace, admin=(not args.mine_only))
        from_namespace = {
            "namespace": args.namespace,
            "projectCount": ns.get("projectCount", 0),
        }
        ids.extend([int(p["id"]) for p in ns.get("projects", []) if p.get("id") is not None])

    ids = sorted({int(x) for x in ids})
    rows = []
    errors = []
    for pid in ids:
        try:
            detail = get_project_detail(client, pid)
            base = detail.get("base") or {}
            rows.append(
                {
                    "projectID": pid,
                    "projectName": base.get("name"),
                    "namespaceID": base.get("namespaceID"),
                    "envs": get_project_env_summary(detail),
                }
            )
        except Exception as e:
            errors.append({"projectID": pid, "error": str(e)})

    rows.sort(key=lambda x: str(x.get("projectName") or ""))
    return {
        "base": client.base,
        "fromNamespace": from_namespace,
        "projectCount": len(rows),
        "projects": rows,
        "errors": errors,
    }


def _collect_target_project_ids(args: argparse.Namespace, client: DevopsClient) -> List[int]:
    ids = list(args.project_ids or [])
    if args.namespace:
        ns = list_namespace_projects(client, args.namespace, admin=(not args.mine_only))
        ids.extend([int(p["id"]) for p in ns.get("projects", []) if p.get("id") is not None])
    ids = sorted({int(x) for x in ids})
    return ids


def cmd_switch_env(args: argparse.Namespace, client: DevopsClient) -> Dict[str, Any]:
    project_ids = _collect_target_project_ids(args, client)
    if not project_ids:
        raise DevopsError("no target projects")

    to_cluster_ids = [int(x) for x in str(args.to_cluster_ids).split(",") if str(x).strip()]
    if not to_cluster_ids:
        raise DevopsError("to_cluster_ids is required")

    changed = []
    skipped = []
    failed = []

    for pid in project_ids:
        try:
            detail = get_project_detail(client, pid)
            base = detail.get("base") or {}
            name = base.get("name") or str(pid)

            deploy = detail.get("deploy") or {}
            count = 0
            items: List[Dict[str, Any]] = []
            for source in ("server", "container"):
                envs = ((deploy.get(source) or {}).get("envs") or [])
                for idx, env in enumerate(envs):
                    if not isinstance(env, dict):
                        continue
                    hit = int(env.get("envID") or 0) == int(args.from_env_id)
                    if not hit and args.from_env_name:
                        hit = str(env.get("name") or "") == str(args.from_env_name)
                    if not hit:
                        continue

                    env["envID"] = int(args.to_env_id)
                    env["name"] = args.to_env_name
                    env["envType"] = args.to_env_type
                    env["relatedClusterIDs"] = list(to_cluster_ids)
                    env["deployOnBuildClusterIDs"] = list(to_cluster_ids)

                    if args.from_cluster_id is not None:
                        from_cid = int(args.from_cluster_id)
                        if from_cid in (env.get("relatedClusterIDs") or []):
                            env["relatedClusterIDs"] = [c for c in env["relatedClusterIDs"] if c != from_cid] + list(to_cluster_ids)
                        if from_cid in (env.get("deployOnBuildClusterIDs") or []):
                            env["deployOnBuildClusterIDs"] = [c for c in env["deployOnBuildClusterIDs"] if c != from_cid] + list(to_cluster_ids)

                    env["relatedClusterIDs"] = sorted({int(c) for c in env.get("relatedClusterIDs") or []})
                    env["deployOnBuildClusterIDs"] = sorted({int(c) for c in env.get("deployOnBuildClusterIDs") or []})

                    count += 1
                    items.append({"source": source, "index": idx})

            if count == 0:
                skipped.append({"projectID": pid, "projectName": name, "reason": "no_matching_env"})
                continue

            resp = None
            if args.apply:
                payload = client.request("/projects", "POST", body=detail)
                client.expect_ok(payload, hint="/projects POST")
                resp = payload.get("data")

            changed.append(
                {
                    "projectID": pid,
                    "projectName": name,
                    "changedEnvEntries": count,
                    "changedItems": items,
                    "updated": bool(args.apply),
                    "result": resp,
                }
            )

        except Exception as e:
            failed.append({"projectID": pid, "error": str(e)})

    return {
        "base": client.base,
        "apply": bool(args.apply),
        "projectTotal": len(project_ids),
        "changedCount": len(changed),
        "skippedCount": len(skipped),
        "failedCount": len(failed),
        "changed": changed,
        "skipped": skipped,
        "failed": failed,
    }


def cmd_latest_main_build(args: argparse.Namespace, client: DevopsClient) -> Dict[str, Any]:
    records = list_build_records(client, project_id=args.project_id, deploy_type=args.deploy_type)
    latest = latest_main_build(records)
    return {
        "base": client.base,
        "projectID": args.project_id,
        "deployType": args.deploy_type,
        "recordCount": len(records),
        "latestMainBuild": latest,
    }


def cmd_trigger_build(args: argparse.Namespace, client: DevopsClient) -> Dict[str, Any]:
    body = {
        "projectID": args.project_id,
        "branchName": args.branch_name,
        "branchValue": args.branch_value,
        "buildServer": bool(args.build_server),
        "buildContainer": bool(args.build_container),
        "disableCache": bool(args.disable_cache),
    }
    payload = client.request("/projects/build", "POST", body=body)
    data = client.expect_ok(payload, hint="/projects/build")
    return {
        "base": client.base,
        "request": body,
        "result": data,
    }


def _wait_process(client: DevopsClient, process_id: str, wait_seconds: int) -> Dict[str, Any]:
    if wait_seconds <= 0:
        return process_deploy_status(client, process_id)

    deadline = time.time() + wait_seconds
    last = process_deploy_status(client, process_id)
    while time.time() < deadline:
        st = sorted(last.get("deployRecordStatuses") or [])
        if st and st[0] in (2, 3, 4, 5):
            return last
        time.sleep(2)
        last = process_deploy_status(client, process_id)
    return last


def _has_first_deploy_safemode_error(client: DevopsClient, process_id: str) -> bool:
    logs = process_logs(client, process_id, offset=0, tail=200).get("logs") or []
    text = json.dumps(logs, ensure_ascii=False)
    return "首次部署请不要使用安全模式" in text


def cmd_deploy_main_latest(args: argparse.Namespace, client: DevopsClient) -> Dict[str, Any]:
    ns_projects = list_namespace_projects(client, args.namespace, admin=(not args.mine_only))
    targets: List[Dict[str, Any]] = []
    for p in ns_projects.get("projects", []):
        pid = p.get("id")
        if pid is None:
            continue
        targets.append({"projectID": int(pid), "projectName": p.get("name")})

    deployed = []
    skipped = []
    failed = []

    for p in targets:
        pid = p["projectID"]
        pname = p.get("projectName") or str(pid)
        try:
            detail = get_project_detail(client, pid)
            deploy = detail.get("deploy") or {}
            container = deploy.get("container") or {}
            envs = container.get("envs") or []
            deployments = container.get("deployments") or []

            env_cfg = None
            for e in envs:
                if int(e.get("envID") or 0) == int(args.env_id):
                    env_cfg = e
                    break
            if env_cfg is None:
                skipped.append({"projectID": pid, "projectName": pname, "reason": "not_bound_target_env"})
                continue

            cluster_ids = [int(c) for c in (env_cfg.get("relatedClusterIDs") or [])]
            if not cluster_ids:
                skipped.append({"projectID": pid, "projectName": pname, "reason": "target_env_no_clusters"})
                continue

            apps = sorted({str(x.get("name")) for x in deployments if x.get("name")})
            if not apps:
                skipped.append({"projectID": pid, "projectName": pname, "reason": "no_container_deployments"})
                continue

            records = list_build_records(client, pid, deploy_type=args.deploy_type)
            latest = latest_main_build(records)
            if not latest:
                skipped.append({"projectID": pid, "projectName": pname, "reason": "no_success_build_on_main"})
                continue

            body = {
                "projectID": pid,
                "envID": int(args.env_id),
                "buildRecordID": int(latest.get("id")),
                "deployType": args.deploy_type,
                "title": args.title or f"auto-main-latest-{time.strftime('%Y%m%d-%H%M%S')}",
                "safeMode": bool(args.safe_mode),
                "deploys": [{"clusterID": cid, "deployments": apps} for cid in cluster_ids],
            }

            first = None
            if args.apply:
                first_payload = client.request("/projects/deploy", "POST", body=body)
                first = client.expect_ok(first_payload, hint="/projects/deploy")
            else:
                first = {"dryRun": True}

            process_ids = (first or {}).get("processIDs") if isinstance(first, dict) else None
            process_id = process_ids[0] if isinstance(process_ids, list) and process_ids else None
            status = _wait_process(client, process_id, args.wait_seconds) if (process_id and args.apply) else None

            retried = None
            if (
                args.apply
                and args.retry_without_safe_mode
                and args.safe_mode
                and process_id
                and status
                and status.get("deployRecordStatuses") == [3]
                and _has_first_deploy_safemode_error(client, process_id)
            ):
                retry_body = dict(body)
                retry_body["safeMode"] = False
                retry_body["title"] = args.title or f"auto-main-latest-retry-nosafe-{time.strftime('%Y%m%d-%H%M%S')}"
                retry_payload = client.request("/projects/deploy", "POST", body=retry_body)
                retried = client.expect_ok(retry_payload, hint="/projects/deploy retry")

            deployed.append(
                {
                    "projectID": pid,
                    "projectName": pname,
                    "buildRecordID": latest.get("id"),
                    "buildVersion": latest.get("version"),
                    "buildSha": latest.get("sha"),
                    "clusters": cluster_ids,
                    "deployments": apps,
                    "firstResult": first,
                    "firstStatus": status,
                    "retryResult": retried,
                }
            )

        except Exception as e:
            failed.append({"projectID": pid, "projectName": pname, "error": str(e)})

    return {
        "base": client.base,
        "namespace": args.namespace,
        "targetEnvID": int(args.env_id),
        "deployType": args.deploy_type,
        "apply": bool(args.apply),
        "projectTotal": len(targets),
        "deployedCount": len(deployed),
        "skippedCount": len(skipped),
        "failedCount": len(failed),
        "deployed": deployed,
        "skipped": skipped,
        "failed": failed,
    }


def cmd_process_status(args: argparse.Namespace, client: DevopsClient) -> Dict[str, Any]:
    rows = [process_deploy_status(client, pid) for pid in args.process_ids]
    return {
        "base": client.base,
        "count": len(rows),
        "items": rows,
    }


def cmd_process_logs(args: argparse.Namespace, client: DevopsClient) -> Dict[str, Any]:
    return process_logs(client, args.process_id, offset=args.offset, tail=args.tail)


def cmd_nacos_export(args: argparse.Namespace, client: DevopsClient) -> Dict[str, Any]:
    payload = client.request(
        "/nacos_config/list",
        "GET",
        params={
            "envID": args.env_id,
            "namespace": args.namespace_id,
            "pageNo": 0,
            "pageSize": 1000,
        },
    )
    data = client.expect_ok(payload, hint="/nacos_config/list")
    rows, total = _extract_list_total(data)

    details = []
    if args.with_content:
        for r in rows:
            data_id = r.get("dataID")
            group = r.get("group")
            if not data_id:
                continue
            dp = client.request(
                "/nacos_config/detail",
                "GET",
                params={
                    "envID": args.env_id,
                    "namespace": args.namespace_id,
                    "dataID": data_id,
                    "group": group,
                },
            )
            dd = client.expect_ok(dp, hint="/nacos_config/detail")
            details.append(
                {
                    "dataID": data_id,
                    "group": group,
                    "type": (dd or {}).get("type"),
                    "description": (dd or {}).get("description"),
                    "content": (dd or {}).get("content"),
                }
            )
    else:
        details = [
            {
                "dataID": r.get("dataID"),
                "group": r.get("group"),
                "type": r.get("type"),
                "description": r.get("description"),
            }
            for r in rows
        ]

    details.sort(key=lambda x: (str(x.get("group") or ""), str(x.get("dataID") or "")))
    return {
        "base": client.base,
        "envID": args.env_id,
        "namespaceID": args.namespace_id,
        "count": total,
        "items": details,
    }


def cmd_nacos_copy(args: argparse.Namespace, client: DevopsClient) -> Dict[str, Any]:
    src_payload = client.request(
        "/nacos_config/list",
        "GET",
        params={
            "envID": args.src_env_id,
            "namespace": args.src_namespace_id,
            "pageNo": 0,
            "pageSize": 1000,
        },
    )
    src_data = client.expect_ok(src_payload, hint="src /nacos_config/list")
    src_rows, _ = _extract_list_total(src_data)

    dst_payload = client.request(
        "/nacos_config/list",
        "GET",
        params={
            "envID": args.dst_env_id,
            "namespace": args.dst_namespace_id,
            "pageNo": 0,
            "pageSize": 1000,
        },
    )
    dst_data = client.expect_ok(dst_payload, hint="dst /nacos_config/list")
    dst_rows, _ = _extract_list_total(dst_data)

    def key(row: Dict[str, Any]) -> str:
        return f"{row.get('group') or ''}||{row.get('dataID') or ''}"

    dst_keys = {key(r) for r in dst_rows}

    created = []
    updated = []
    skipped = []
    failed = []

    for row in src_rows:
        data_id = row.get("dataID")
        group = row.get("group")
        if not data_id:
            continue
        k = key(row)

        if (k in dst_keys) and (not args.overwrite):
            skipped.append({"dataID": data_id, "group": group, "reason": "exists"})
            continue

        try:
            detail_payload = client.request(
                "/nacos_config/detail",
                "GET",
                params={
                    "envID": args.src_env_id,
                    "namespace": args.src_namespace_id,
                    "dataID": data_id,
                    "group": group,
                },
            )
            detail = client.expect_ok(detail_payload, hint="src /nacos_config/detail") or {}

            body = {
                "envID": args.dst_env_id,
                "namespace": args.dst_namespace_id,
                "projectID": detail.get("projectID") or 0,
                "dataID": data_id,
                "group": group,
                "type": detail.get("type") or "TEXT",
                "content": detail.get("content") or "",
                "description": detail.get("description") or "",
            }

            if k in dst_keys:
                up = client.request("/nacos_config", "PUT", body=body)
                client.expect_ok(up, hint="/nacos_config PUT")
                updated.append({"dataID": data_id, "group": group})
            else:
                cr = client.request("/nacos_config", "POST", body=body)
                client.expect_ok(cr, hint="/nacos_config POST")
                created.append({"dataID": data_id, "group": group})
                dst_keys.add(k)

        except Exception as e:
            failed.append({"dataID": data_id, "group": group, "error": str(e)})

    return {
        "base": client.base,
        "source": {"envID": args.src_env_id, "namespaceID": args.src_namespace_id, "count": len(src_rows)},
        "target": {"envID": args.dst_env_id, "namespaceID": args.dst_namespace_id, "countBefore": len(dst_rows)},
        "overwrite": bool(args.overwrite),
        "createdCount": len(created),
        "updatedCount": len(updated),
        "skippedCount": len(skipped),
        "failedCount": len(failed),
        "created": sorted(created, key=lambda x: (x["group"], x["dataID"])),
        "updated": sorted(updated, key=lambda x: (x["group"], x["dataID"])),
        "skipped": sorted(skipped, key=lambda x: (x["group"], x["dataID"])),
        "failed": failed,
    }


def cmd_nacos_rewrite_namespace_id(args: argparse.Namespace, client: DevopsClient) -> Dict[str, Any]:
    list_payload = client.request(
        "/nacos_config/list",
        "GET",
        params={
            "envID": args.env_id,
            "namespace": args.namespace_id,
            "pageNo": 0,
            "pageSize": 1000,
        },
    )
    list_data = client.expect_ok(list_payload, hint="/nacos_config/list")
    rows, _ = _extract_list_total(list_data)

    changed = []
    skipped = []
    failed = []

    for r in rows:
        data_id = r.get("dataID")
        group = r.get("group")
        if not data_id:
            continue

        try:
            dp = client.request(
                "/nacos_config/detail",
                "GET",
                params={
                    "envID": args.env_id,
                    "namespace": args.namespace_id,
                    "dataID": data_id,
                    "group": group,
                },
            )
            dd = client.expect_ok(dp, hint="/nacos_config/detail") or {}
            content = str(dd.get("content") or "")

            new_content, found_count, content_changed = _replace_namespace_id_content(content, args.value)
            if found_count == 0:
                skipped.append({"dataID": data_id, "group": group, "reason": "no_namespace_id_field"})
                continue
            if not content_changed:
                skipped.append({"dataID": data_id, "group": group, "reason": "already_target_value"})
                continue

            if args.apply:
                body = {
                    "envID": args.env_id,
                    "namespace": args.namespace_id,
                    "projectID": dd.get("projectID") or 0,
                    "dataID": data_id,
                    "group": group,
                    "type": dd.get("type") or "TEXT",
                    "content": new_content,
                    "description": dd.get("description") or "",
                }
                up = client.request("/nacos_config", "PUT", body=body)
                client.expect_ok(up, hint="/nacos_config PUT")

            changed.append(
                {
                    "dataID": data_id,
                    "group": group,
                    "namespaceIdFieldCount": found_count,
                    "updated": bool(args.apply),
                }
            )

        except Exception as e:
            failed.append({"dataID": data_id, "group": group, "error": str(e)})

    return {
        "base": client.base,
        "envID": args.env_id,
        "namespaceID": args.namespace_id,
        "targetValue": args.value,
        "apply": bool(args.apply),
        "changedCount": len(changed),
        "skippedCount": len(skipped),
        "failedCount": len(failed),
        "changed": sorted(changed, key=lambda x: (x["group"], x["dataID"])),
        "skipped": sorted(skipped, key=lambda x: (x["group"], x["dataID"])),
        "failed": failed,
    }


def _write_output(result: Dict[str, Any], output: Optional[str]) -> None:
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if output:
        with open(output, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"WROTE {output}")
    print(text)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="publish-system operation scripts")
    p.add_argument("--output", help="write JSON output file")

    sp = p.add_subparsers(dest="cmd", required=True)

    s = sp.add_parser("namespace-projects", help="list projects by namespace")
    s.add_argument("--namespace", required=True)
    s.add_argument("--mine-only", action="store_true", help="use /projects instead of /projects/admin")

    s = sp.add_parser("project-envs", help="show project bound environments")
    s.add_argument("--project-id", dest="project_ids", type=int, action="append", help="repeatable")
    s.add_argument("--namespace", help="collect ids from namespace first")
    s.add_argument("--mine-only", action="store_true")

    s = sp.add_parser("switch-env", help="switch project deploy env+cluster in configs")
    s.add_argument("--project-id", dest="project_ids", type=int, action="append", help="repeatable")
    s.add_argument("--namespace", help="collect ids from namespace first")
    s.add_argument("--mine-only", action="store_true")
    s.add_argument("--from-env-id", type=int, required=True)
    s.add_argument("--from-env-name")
    s.add_argument("--to-env-id", type=int, required=True)
    s.add_argument("--to-env-name", required=True)
    s.add_argument("--to-env-type", default="Testing")
    s.add_argument("--from-cluster-id", type=int)
    s.add_argument("--to-cluster-ids", required=True, help="comma-separated, e.g. 34533 or 1,2")
    s.add_argument("--apply", action="store_true", help="persist changes")

    s = sp.add_parser("latest-main-build", help="find latest success build on main")
    s.add_argument("--project-id", type=int, required=True)
    s.add_argument("--deploy-type", default="container")

    s = sp.add_parser("trigger-build", help="trigger project build")
    s.add_argument("--project-id", type=int, required=True)
    s.add_argument("--branch-name", default="发布分支")
    s.add_argument("--branch-value", default="main")
    s.add_argument("--build-container", action="store_true", default=False)
    s.add_argument("--build-server", action="store_true", default=False)
    s.add_argument("--disable-cache", action="store_true")

    s = sp.add_parser("deploy-main-latest", help="deploy latest main builds for namespace projects")
    s.add_argument("--namespace", required=True)
    s.add_argument("--env-id", type=int, required=True)
    s.add_argument("--deploy-type", default="container")
    s.add_argument("--safe-mode", action="store_true", default=False)
    s.add_argument("--retry-without-safe-mode", action="store_true")
    s.add_argument("--wait-seconds", type=int, default=0)
    s.add_argument("--title")
    s.add_argument("--mine-only", action="store_true")
    s.add_argument("--apply", action="store_true")

    s = sp.add_parser("process-status", help="query process + deploy status by process IDs")
    s.add_argument("--process-id", dest="process_ids", action="append", required=True, help="repeatable")

    s = sp.add_parser("process-logs", help="query process logs")
    s.add_argument("--process-id", required=True)
    s.add_argument("--offset", type=int, default=0)
    s.add_argument("--tail", type=int, default=80)

    s = sp.add_parser("nacos-export", help="export nacos configs for env+namespace")
    s.add_argument("--env-id", required=True)
    s.add_argument("--namespace-id", required=True)
    s.add_argument("--with-content", action="store_true")

    s = sp.add_parser("nacos-copy", help="copy nacos configs from src to dst")
    s.add_argument("--src-env-id", required=True)
    s.add_argument("--src-namespace-id", required=True)
    s.add_argument("--dst-env-id", required=True)
    s.add_argument("--dst-namespace-id", required=True)
    s.add_argument("--overwrite", action="store_true")

    s = sp.add_parser("nacos-rewrite-namespace-id", help="replace namespace_id fields in nacos contents")
    s.add_argument("--env-id", required=True)
    s.add_argument("--namespace-id", required=True)
    s.add_argument("--value", required=True)
    s.add_argument("--apply", action="store_true")

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        client = DevopsClient.from_env()

        if args.cmd == "namespace-projects":
            result = cmd_namespace_projects(args, client)
        elif args.cmd == "project-envs":
            result = cmd_project_envs(args, client)
        elif args.cmd == "switch-env":
            result = cmd_switch_env(args, client)
        elif args.cmd == "latest-main-build":
            result = cmd_latest_main_build(args, client)
        elif args.cmd == "trigger-build":
            result = cmd_trigger_build(args, client)
        elif args.cmd == "deploy-main-latest":
            result = cmd_deploy_main_latest(args, client)
        elif args.cmd == "process-status":
            result = cmd_process_status(args, client)
        elif args.cmd == "process-logs":
            result = cmd_process_logs(args, client)
        elif args.cmd == "nacos-export":
            result = cmd_nacos_export(args, client)
        elif args.cmd == "nacos-copy":
            result = cmd_nacos_copy(args, client)
        elif args.cmd == "nacos-rewrite-namespace-id":
            result = cmd_nacos_rewrite_namespace_id(args, client)
        else:
            raise DevopsError(f"unknown cmd: {args.cmd}")

        _write_output(result, args.output)
        return 0

    except DevopsError as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 2
    except Exception as e:
        print(json.dumps({"ok": False, "error": f"unexpected: {e}"}, ensure_ascii=False), file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
