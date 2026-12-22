# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {}
# META }

# CELL ********************

import base64
import json
import time
import sempy.fabric as fabric

# ==============================================================================
# KONFIGURACJA: 13 RAPORTÓW PORTFOLIO -> 00_fabric-analytics-hub (THIN REPORTS)
# ==============================================================================
HUB_WORKSPACE_ID = fabric.get_workspace_id()

REPORTS_TO_SYNC = [
    # (src_ws_id, src_report_id, src_model_id, hub_report_name, section)
    ("4e609ca2-4ac4-4f95-865c-809888b75e38", "99fea0b5-ac81-45f8-a7f9-eecac5accc44", "2d822127-0034-4c8d-8b6f-62c3fca374a9", "01 - Global Sales Performance", "Executive & Commerce"),
    ("4e609ca2-4ac4-4f95-865c-809888b75e38", "21dbfd0a-84e2-4396-a3d1-dcf701f3674c", "12a52df1-e4a2-4eeb-ac53-410fd23e14f4", "01 - Semantic Model Health", "Governance & Security"),
    ("71d36168-3a0c-4516-b47f-e0f1a71660bc", "ace3a240-c81a-4c60-995e-ae94efe3f06b", "08900fe2-85e6-45fe-9f47-6024db1ae868", "02 - Contoso Commerce Executive", "Executive & Commerce"),
    ("efc72587-61ba-4a1e-9c8d-811416f33027", "2886c470-186b-4ffb-94c1-92998c5ab722", "f49d35b2-acb6-46bf-a118-6d8e0aa8a244", "03 - NYC Taxi Advanced Analytics", "Advanced Analytics & ML"),
    ("62823219-97ec-413a-b9df-33901ded29df", "c56764af-f044-43e4-87cd-b1f2db6b7fa7", "3b616ad5-0384-497a-92ca-16099f3d34d4", "04 - Predictive Maintenance ML", "Advanced Analytics & ML"),
    ("cbeef3df-176d-42fa-943e-9b27ba6fc43a", "dffc97b2-1ae1-47be-bb6a-bffe31269a73", "15af17aa-7e50-42b8-bf5d-2e66eee3efda", "05 - Workday Monitor", "Personal Lab"),
    ("cbeef3df-176d-42fa-943e-9b27ba6fc43a", "de25f558-970f-47dd-aa1f-1538ce04c0f8", "523f7df7-c700-4f8e-9f2e-c4e96af1223c", "05 - Professional Profile", "Personal Lab"),
    ("8f884394-33ba-4d62-bed2-a3f3e69c2dc0", "dac2b0e8-3409-4767-b14e-b57ecc469926", "99e21737-c70c-4b1a-bf49-f453b47d3a11", "06 - Commerce Sales", "Executive & Commerce"),
    ("5b6d80b6-785f-42fe-bec3-2fd4653e79a2", "de43dada-ccf6-48c8-a649-4cada004aebd", "522026d0-b57f-4eba-ae68-542db57bf6c1", "07 - Contoso Clean Analytics", "Executive & Commerce"),
    ("c7cd7ada-b82b-42df-a430-002cfaf90309", "c87c6000-98b9-4aa0-9a87-51d1c3a79660", "03fc011c-9f1a-4cea-ac9f-315b9d861840", "09 - Northwind Executive", "Executive & Commerce"),
    ("b85d97c5-08ab-42b5-9e80-4671a289527f", "7897da8e-97fa-4ae2-9215-a6918438e2cf", "eb2310a7-1ba4-43aa-9b95-80140b4c5c89", "14 - Retail Analytics", "Executive & Commerce"),
    ("e045da94-0036-456b-9036-8021399f2e8e", "3d7e51ec-8cd1-40fa-8e1f-cc2d58416df8", "c1b08ed2-7fd6-49bf-8040-6d2abda7d724", "15 - Security Posture", "Governance & Security"),
    ("4f1d3bba-4b2a-4cd9-9fca-c8c86274c8f9", "3a60be96-96a0-422a-aba0-158e6018e948", "083ac8bd-94e2-4bd4-8c7f-0e65a9af46ee", "16 - BI Analytics PBIR Suite", "Advanced Analytics & ML"),
]


# ==============================================================================
# POMOCNICZE FUNKCJE REST API
# ==============================================================================
def wait_for_lro(client: fabric.FabricRestClient, resp, expect_json: bool = False):
    if resp.status_code in (200, 201):
        return resp.json() if expect_json else resp
    if resp.status_code == 202:
        loc = resp.headers.get("Location")
        retry_after = int(resp.headers.get("Retry-After", "2"))
        rel_loc = loc.replace("https://api.fabric.microsoft.com/", "").lstrip("/")
        while True:
            time.sleep(max(retry_after, 2))
            status_resp = client.get(rel_loc)
            data = status_resp.json()
            state = data.get("status")
            if state == "Succeeded":
                if not expect_json:
                    return status_resp
                res_loc = status_resp.headers.get("Location")
                if res_loc and res_loc != loc:
                    rel_res = res_loc.replace(
                        "https://api.fabric.microsoft.com/", ""
                    ).lstrip("/")
                    return client.get(rel_res).json()
                return client.get(f"{rel_loc.rstrip('/')}/result").json()
            if state in ("Failed", "Cancelled"):
                raise RuntimeError(f"LRO {state}: {data.get('error')}")
    raise RuntimeError(f"HTTP {resp.status_code}: {resp.text}")


def b64_json(obj: dict) -> str:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(raw).decode("utf-8")


def get_source_parts(client: fabric.FabricRestClient, ws_id: str, rep_id: str) -> tuple[str, list[dict]]:
    for fmt_q, label in (("?format=PBIR", "PBIR"), ("", "PBIR-Legacy")):
        resp = client.post(f"v1/workspaces/{ws_id}/reports/{rep_id}/getDefinition{fmt_q}")
        if resp.status_code in (200, 201, 202):
            body = wait_for_lro(client, resp, expect_json=True)
            parts = body.get("definition", {}).get("parts", [])
            return label, parts
    raise RuntimeError(f"getDefinition failed for report {rep_id} in workspace {ws_id}")


def rebind_parts(parts: list[dict], model_id: str, hub_name: str, section: str, is_update: bool) -> list[dict]:
    out = []
    for p in parts:
        path = p["path"]
        if path == ".platform":
            if is_update:
                continue
            plat = json.loads(base64.b64decode(p["payload"]).decode("utf-8"))
            plat["metadata"]["displayName"] = hub_name
            plat["metadata"]["description"] = f"Portfolio Hub [{section}]"
            plat["config"]["logicalId"] = "00000000-0000-0000-0000-000000000000"
            out.append({"path": path, "payload": b64_json(plat), "payloadType": "InlineBase64"})
        elif path == "definition.pbir":
            pbir = json.loads(base64.b64decode(p["payload"]).decode("utf-8"))
            pbir["datasetReference"] = {
                "byConnection": {"connectionString": f"semanticmodelid={model_id}"}
            }
            out.append({"path": path, "payload": b64_json(pbir), "payloadType": "InlineBase64"})
        else:
            out.append(p)
    return out


# ==============================================================================
# URUCHOMIENIE SYNCHRONIZACJI
# ==============================================================================
client = fabric.FabricRestClient()
existing = {
    r["displayName"]: r["id"]
    for r in client.get(f"v1/workspaces/{HUB_WORKSPACE_ID}/reports").json().get("value", [])
}

ok, failed = [], []
for src_ws, src_rep, src_model, hub_name, section in REPORTS_TO_SYNC:
    try:
        fmt, raw_parts = get_source_parts(client, src_ws, src_rep)
        is_update = hub_name in existing
        parts = rebind_parts(raw_parts, src_model, hub_name, section, is_update)

        if is_update:
            rep_id = existing[hub_name]
            resp = client.post(
                f"v1/workspaces/{HUB_WORKSPACE_ID}/reports/{rep_id}/updateDefinition",
                json={"definition": {"parts": parts}},
            )
            wait_for_lro(client, resp)
            action = "UPDATED"
        else:
            resp = client.post(
                f"v1/workspaces/{HUB_WORKSPACE_ID}/reports",
                json={
                    "displayName": hub_name,
                    "description": f"Portfolio Hub [{section}]",
                    "definition": {"parts": parts},
                },
            )
            wait_for_lro(client, resp)
            action = "CREATED"

        print(f"OK      [{action:7s}] [{fmt:11s}] {hub_name} ({len(parts)} parts)")
        ok.append(hub_name)
    except Exception as e:
        print(f"FAILED  {hub_name}: {e}")
        failed.append((hub_name, str(e)))

print(f"\n=== PODSUMOWANIE: {len(ok)}/{len(REPORTS_TO_SYNC)} OK | {len(failed)} błędów ===")
if failed:
    for name, err in failed:
        print(f" - {name}: {err}")


# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
