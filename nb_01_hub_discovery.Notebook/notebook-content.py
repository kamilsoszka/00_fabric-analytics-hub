# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {}
# META }

# CELL ********************

import json
import sempy.fabric as fabric

HUB_WORKSPACE = "00_fabric-analytics-hub"
client = fabric.FabricRestClient()

workspaces = client.get("v1/workspaces").json().get("value", [])
inventory = []

for ws in sorted(workspaces, key=lambda x: x.get("displayName", "")):
    ws_name = ws.get("displayName", "")
    ws_id = ws.get("id")
    if ws_name == HUB_WORKSPACE:
        continue

    entry = {"workspace": ws_name, "id": ws_id, "reports": [], "models": []}
    try:
        reps = client.get(f"v1/workspaces/{ws_id}/reports").json().get("value", [])
        entry["reports"] = [{"name": r["displayName"], "id": r["id"]} for r in reps]
    except Exception as e:
        entry["reports_error"] = str(e)

    try:
        mods = client.get(f"v1/workspaces/{ws_id}/semanticModels").json().get("value", [])
        entry["models"] = [{"name": m["displayName"], "id": m["id"]} for m in mods]
    except Exception as e:
        entry["models_error"] = str(e)

    inventory.append(entry)

total_reports = sum(len(x["reports"]) for x in inventory)
print(f"Workspaces: {len(inventory)} | Total reports: {total_reports}\n")
print("=== HUB_INVENTORY_START ===")
print(json.dumps(inventory, ensure_ascii=False, indent=2))
print("=== HUB_INVENTORY_END ===")


# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
