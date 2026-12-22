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
import uuid
import sempy.fabric as fabric

APP_NAME = "app_analytics_portfolio"
AUDIENCE_NAME = "Portfolio"
APP_DESCRIPTION = (
    "Central Microsoft Fabric Analytics Portfolio Hub — 13 PBIR reports "
    "rebound cross-workspace to live semantic models."
)

SECTIONS = [
    ("Executive & Commerce", [
        "01 - Global Sales Performance",
        "02 - Contoso Commerce Executive",
        "06 - Commerce Sales",
        "07 - Contoso Clean Analytics",
        "09 - Northwind Executive",
        "14 - Retail Analytics",
    ]),
    ("Advanced Analytics & ML", [
        "16 - BI Analytics PBIR Suite",
        "03 - NYC Taxi Advanced Analytics",
        "04 - Predictive Maintenance ML",
    ]),
    ("Governance & Security", [
        "15 - Security Posture",
        "01 - Semantic Model Health",
    ]),
    ("Personal Lab", [
        "05 - Workday Monitor",
        "05 - Professional Profile",
    ]),
]

LINKS = [
    ("GitHub Portfolio (kamilsoszka)", "https://github.com/kamilsoszka"),
    ("16 - BI Analytics PBIR Repo", "https://github.com/kamilsoszka/16_fabric-bi-analytics-pbir"),
]

NAMESPACE = uuid.UUID("16000000-0000-0000-0000-000000000016")


def det_guid(key: str) -> str:
    return str(uuid.uuid5(NAMESPACE, key))


def b64_json(obj: dict) -> str:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(raw).decode("utf-8")


def wait_for_lro(client: fabric.FabricRestClient, resp):
    if resp.status_code in (200, 201):
        return resp
    if resp.status_code == 202:
        loc = resp.headers.get("Location")
        retry_after = int(resp.headers.get("Retry-After", "2"))
        rel_loc = loc.replace("https://api.fabric.microsoft.com/", "").lstrip("/")
        while True:
            time.sleep(max(retry_after, 2))
            status_resp = client.get(rel_loc)
            data = status_resp.json()
            state = data.get("status")
            print(f"LRO status: {state}")
            if state == "Succeeded":
                return status_resp
            if state in ("Failed", "Cancelled"):
                raise RuntimeError(f"LRO {state}: {json.dumps(data, ensure_ascii=False)}")
    raise RuntimeError(f"HTTP {resp.status_code}: {resp.text}")


client = fabric.FabricRestClient()
hub_ws_id = fabric.get_workspace_id()

items_resp = client.get(f"v1/workspaces/{hub_ws_id}/items?type=Report").json().get("value", [])
report_map = {it["displayName"]: it for it in items_resp}

# ==============================================================================
# 1. BUDOWA DEFINICJI OrgApp (v2.0.0) + PŁASKIE elementReferences DLA AUDIENCE
# ==============================================================================
overview_id = det_guid("overview:main")
elements = [
    {
        "elementType": "overview",
        "elementId": overview_id,
        "displayName": "Overview",
        "header": {
            "title": "Fabric Analytics Portfolio Hub",
            "body": (
                "Centralized Org App uniting 13 interactive PBIR reports across "
                "Executive & Commerce, Advanced Analytics & ML, Governance & Security, "
                "and Personal Lab — connected cross-workspace to live semantic models "
                "with zero data duplication."
            ),
            "showTheme": True,
        },
        "isHidden": False,
    }
]

element_refs = [{"elementId": overview_id, "isElementHidden": False}]

attached = 0
for sec_name, rep_names in SECTIONS:
    children = []
    for rname in rep_names:
        it = report_map.get(rname)
        if not it:
            print(f"WARNING: brak raportu '{rname}'")
            continue
        el_id = det_guid(f"item:{rname}")
        folder_id = it.get("folderId") or hub_ws_id
        children.append(
            {
                "elementType": "item",
                "elementId": el_id,
                "itemId": it["id"],
                "folderObjectId": folder_id,
                "itemType": "Report",
                "displayName": rname,
                "isHidden": False,
            }
        )
        element_refs.append(
            {
                "elementId": el_id,
                "itemType": "Report",
                "itemId": it["id"],
                "folderObjectId": folder_id,
                "isElementHidden": False,
            }
        )
        attached += 1

    elements.append(
        {
            "elementType": "section",
            "elementId": det_guid(f"section:{sec_name}"),
            "displayName": sec_name,
            "elements": children,
        }
    )

link_children = []
for label, url in LINKS:
    el_id = det_guid(f"link:{label}")
    link_children.append(
        {
            "elementType": "link",
            "elementId": el_id,
            "displayName": label,
            "url": url,
            "linkType": "newtab",
            "isHidden": False,
        }
    )
    element_refs.append({"elementId": el_id, "isElementHidden": False})

elements.append(
    {
        "elementType": "section",
        "elementId": det_guid("section:GitHub & Code"),
        "displayName": "GitHub & Code",
        "elements": link_children,
    }
)

app_def = {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/orgapp/definition/orgAppDefinition/2.0.0/schema.json",
    "settings": {
        "theme": {
            "background": "#0F172A",
            "foreground": "#FFFFFF",
            "backgroundHover": "#1E293B",
            "backgroundSelected": "#2563EB",
            "backgroundPressed": "#1D4ED8",
        },
        "experienceSettings": {
            "navigationPane": {
                "isHidden": False,
                "isCollapsed": False,
                "independentPageNavigation": True,
            }
        },
        "itemTypeSettings": {
            "report": {"hidePagePane": False}
        },
        "audienceSettings": {
            "hideAudienceTabs": True,
            "hideAllTab": False,
        },
    },
    "elements": elements,
}

app_parts = [{"path": "definition.json", "payload": b64_json(app_def), "payloadType": "InlineBase64"}]

# ==============================================================================
# 2. CREATE / UPDATE OrgApp
# ==============================================================================
existing_apps = client.get(f"v1/workspaces/{hub_ws_id}/orgApps").json().get("value", [])
existing_app = next((a for a in existing_apps if a["displayName"] == APP_NAME), None)

if existing_app is None:
    print(f"Tworzę Org App '{APP_NAME}' ({attached} raportów)...")
    resp = client.post(
        f"v1/workspaces/{hub_ws_id}/orgApps",
        json={"displayName": APP_NAME, "description": APP_DESCRIPTION, "definition": {"parts": app_parts}},
    )
    wait_for_lro(client, resp)
    apps_after = client.get(f"v1/workspaces/{hub_ws_id}/orgApps").json().get("value", [])
    app_id = next(a["id"] for a in apps_after if a["displayName"] == APP_NAME)
else:
    app_id = existing_app["id"]
    print(f"Aktualizuję Org App '{APP_NAME}' (ID: {app_id}, {attached} raportów)...")
    resp = client.post(
        f"v1/workspaces/{hub_ws_id}/orgApps/{app_id}/updateDefinition",
        json={"definition": {"parts": app_parts}},
    )
    wait_for_lro(client, resp)

# ==============================================================================
# 3. CREATE / UPDATE WYMAGANEJ OrgAppAudience (WYŚWIETLA ELEMENTY W APLIKACJI!)
# ==============================================================================
aud_def = {
    "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/orgappaudience/definition/orgAppAudienceDefinition/1.0.0/schema.json",
    "parentAppId": app_id,
    "settings": {
        "hasAccessToHiddenContent": False,
        "tabOrder": 0,
    },
    "elementReferences": element_refs,
}

aud_parts = [{"path": "definition.json", "payload": b64_json(aud_def), "payloadType": "InlineBase64"}]

existing_auds = client.get(f"v1/workspaces/{hub_ws_id}/orgAppAudiences").json().get("value", [])
existing_aud = next((a for a in existing_auds if a["displayName"] == AUDIENCE_NAME), None)

if existing_aud is None:
    print(f"Tworzę OrgAppAudience '{AUDIENCE_NAME}' ({len(element_refs)} referencji)...")
    resp = client.post(
        f"v1/workspaces/{hub_ws_id}/orgAppAudiences",
        json={
            "displayName": AUDIENCE_NAME,
            "description": "Default audience with all portfolio reports and links.",
            "definition": {"parts": aud_parts},
        },
    )
    wait_for_lro(client, resp)
else:
    aud_id = existing_aud["id"]
    print(f"Aktualizuję OrgAppAudience '{AUDIENCE_NAME}' (ID: {aud_id}, {len(element_refs)} referencji)...")
    resp = client.post(
        f"v1/workspaces/{hub_ws_id}/orgAppAudiences/{aud_id}/updateDefinition",
        json={"definition": {"parts": aud_parts}},
    )
    wait_for_lro(client, resp)

app_url = f"https://app.fabric.microsoft.com/groups/{hub_ws_id}/orgapps/{app_id}"
print(f"\nGOTOWE! Odśwież i otwórz:\n{app_url}")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
