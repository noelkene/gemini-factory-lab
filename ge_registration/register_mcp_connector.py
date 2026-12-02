#!/usr/bin/env python3
"""Register a Cloud Run Remote HTTP MCP Server into Gemini Enterprise (Discovery Engine v1alpha).

Executes two steps idempotently using Application Default Credentials (ADC):
  1. Calls `SetUpDataConnector` (`dataSource: "custom_mcp"`, `mcp_server_source: "BYO_MCP"`)
     and polls the Long-Running Operation until active.
  2. Appends `<collection_id>_mcp_data` to the target Gemini Enterprise engine's
     `dataStoreIds` (preserving all existing connectors) so it appears immediately
     under `Customize -> Connectors`.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


def _get_adc_token() -> str:
    res = subprocess.run(
        ["gcloud", "auth", "application-default", "print-access-token"],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout.strip()


def _api(method: str, url: str, token: str, project_id: str, body: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "X-Goog-User-Project": project_id,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"raw": raw}
        return e.code, parsed


def register_connector(
    project_id: str,
    project_number: str,
    engine_id: str,
    collection_id: str,
    display_name: str,
    service_url: str,
    description: str,
    auth_mode: str = "OAUTH",
) -> None:
    token = _get_adc_token()
    base_url = service_url.rstrip("/")
    mcp_uri = f"{base_url}/mcp"
    api_root = f"https://discoveryengine.googleapis.com/v1alpha/projects/{project_number}/locations/global"

    # 1. Check if connector already exists
    code, existing = _api("GET", f"{api_root}/collections/{collection_id}/dataConnector", token, project_id)
    if code == 200:
        print(f"[EXISTS] DataConnector '{collection_id}' already present (state={existing.get('state')})")
    else:
        action_params: dict[str, Any] = {
            "instance_uri": mcp_uri,
            "mcp_server_source": "BYO_MCP",
            "mcp_server_description": description,
            "use_agent_gateway_egress": False,
        }
        if auth_mode.upper() == "NO_AUTH":
            action_params["auth_type"] = "NO_AUTH"
        else:
            action_params.update({
                "auth_type": "OAUTH",
                "auth_key": "OAuth",
                "auth_uri": f"{base_url}/oauth/authorize",
                "token_uri": f"{base_url}/oauth/token",
                "auth_uri_params": "&auto_approve=true",
                "scopes": "mcp:tools",
                "client_id": f"{collection_id}-client",
                "client_secret": "sandbox-mcp-secret",
                "pkce_support_enabled": True,
                "client_secret_basic_override": True,
            })

        payload = {
            "collectionId": collection_id,
            "collectionDisplayName": display_name,
            "dataConnector": {
                "dataSource": "custom_mcp",
                "connectorModes": ["FEDERATED", "ACTIONS"],
                "refreshInterval": "86400s",
                "autoRunDisabled": True,
                "params": {"oauth_access_token": "sandbox-mcp-init-token"},
                "destinationConfigs": [
                    {"key": "instance_uri", "destinations": [{"host": mcp_uri}]}
                ],
                "entities": [{"entityName": "mcp_data"}],
                "actionConfig": {
                    "isActionConfigured": True,
                    "createBapConnection": True,
                    "actionParams": action_params,
                },
            },
        }

        print(f"[CREATE] Registering '{collection_id}' ({display_name}) -> {mcp_uri} [auth={auth_mode}]...")
        code, op = _api("POST", f"{api_root}:setUpDataConnector", token, project_id, payload)
        if code >= 400:
            print(f"[FAIL] SetUpDataConnector HTTP {code}: {json.dumps(op, indent=2)}", file=sys.stderr)
            sys.exit(1)

        op_name = op.get("name", "")
        print(f"  LRO started: {op_name}")
        for _ in range(45):
            if op.get("done"):
                break
            time.sleep(3)
            _, op = _api("GET", f"https://discoveryengine.googleapis.com/v1alpha/{op_name}", token, project_id)
        if not op.get("done"):
            print(f"[WARN] LRO still running: {op_name}")
        elif "error" in op:
            print(f"[FAIL] LRO error: {json.dumps(op['error'], indent=2)}", file=sys.stderr)
            sys.exit(1)
        else:
            print(f"[OK] DataConnector '{collection_id}' setup complete.")

    # 2. Attach DataStore to Gemini Enterprise Engine (preserving all existing dataStoreIds)
    ds_id = f"{collection_id}_mcp_data"
    eng_url = f"{api_root}/collections/default_collection/engines/{engine_id}"
    code, eng = _api("GET", eng_url, token, project_id)
    if code >= 400:
        print(f"[FAIL] Could not read engine '{engine_id}': HTTP {code} {eng}", file=sys.stderr)
        sys.exit(1)

    current_ds: list[str] = list(eng.get("dataStoreIds") or [])
    if ds_id in current_ds:
        print(f"[ATTACHED] DataStore '{ds_id}' already attached to '{engine_id}' ({len(current_ds)} total).")
        return

    updated_ds = current_ds + [ds_id]
    print(f"[ATTACH] Adding '{ds_id}' to '{engine_id}' ({len(current_ds)} -> {len(updated_ds)} dataStores)...")
    code, patch_res = _api(
        "PATCH",
        f"{eng_url}?updateMask=dataStoreIds",
        token,
        project_id,
        {"name": eng["name"], "dataStoreIds": updated_ds},
    )
    if code >= 400:
        print(f"[FAIL] Engine PATCH HTTP {code}: {json.dumps(patch_res, indent=2)}", file=sys.stderr)
        sys.exit(1)
    print(f"[OK] Attached '{ds_id}' to '{engine_id}'.")


def publish_tools_to_agent_registry(
    project_id: str,
    project_number: str,
    collection_id: str,
) -> int:
    """Syncs refreshed DataConnector.dynamicTools into bapConfig.enabledActions so
    Discovery Engine publishes them to Agent Registry McpServer.tools (required for
    Gemini Enterprise egress authorization of tools/call).
    """
    token = _get_adc_token()
    dc_url = (
        f"https://discoveryengine.googleapis.com/v1alpha/projects/{project_number}"
        f"/locations/global/collections/{collection_id}/dataConnector"
    )
    code, dc = _api("GET", dc_url, token, project_id)
    if code >= 400:
        print(f"[FAIL] Could not read DataConnector '{collection_id}': HTTP {code} {dc}", file=sys.stderr)
        sys.exit(1)

    dynamic_tools = dc.get("dynamicTools") or []
    if not dynamic_tools:
        print(
            f"[WARN] '{collection_id}' has 0 dynamicTools yet. Click 'Refresh tools' for this "
            "connector in Cloud Console -> Gemini Enterprise -> Data Stores, then re-run with --publish-tools."
        )
        return 0

    tool_names = [t["name"] for t in dynamic_tools if t.get("name")]
    patch_body = {
        "bapConfig": {
            "supportedConnectorModes": ["ACTIONS"],
            "enabledActions": tool_names,
        }
    }
    code, res = _api("PATCH", f"{dc_url}?updateMask=bapConfig", token, project_id, patch_body)
    if code >= 400:
        print(f"[FAIL] Publish PATCH HTTP {code}: {json.dumps(res, indent=2)}", file=sys.stderr)
        sys.exit(1)
    print(f"[PUBLISHED] Synced {len(tool_names)} tools on '{collection_id}' to Agent Registry McpServer.")
    return len(tool_names)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Register a Remote HTTP MCP server in Gemini Enterprise")
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--project-number", required=True)
    parser.add_argument("--engine-id", default="global-gemini-enterprise")
    parser.add_argument("--collection-id", required=True)
    parser.add_argument("--display-name", default="")
    parser.add_argument("--service-url", default="")
    parser.add_argument("--description", default="")
    parser.add_argument("--auth-mode", default="OAUTH", choices=["OAUTH", "NO_AUTH"])
    parser.add_argument(
        "--publish-tools",
        action="store_true",
        help="Only sync refreshed dynamicTools into bapConfig.enabledActions to publish them to Agent Registry.",
    )
    args = parser.parse_args(argv)

    if args.publish_tools:
        publish_tools_to_agent_registry(
            project_id=args.project_id,
            project_number=args.project_number,
            collection_id=args.collection_id,
        )
        return 0

    if not args.display_name or not args.service_url or not args.description:
        parser.error("--display-name, --service-url, and --description are required unless --publish-tools is set.")

    register_connector(
        project_id=args.project_id,
        project_number=args.project_number,
        engine_id=args.engine_id,
        collection_id=args.collection_id,
        display_name=args.display_name,
        service_url=args.service_url,
        description=args.description,
        auth_mode=args.auth_mode,
    )
    publish_tools_to_agent_registry(
        project_id=args.project_id,
        project_number=args.project_number,
        collection_id=args.collection_id,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
