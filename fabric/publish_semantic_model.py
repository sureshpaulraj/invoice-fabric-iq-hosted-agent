import argparse
import base64
import json
import shutil
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import UUID

FABRIC = "https://api.fabric.microsoft.com"
MODEL = "Invoice Operations Demo"

# M expression types, TMDL data types.
TYPES = {"s": ("text", "string"), "i": ("Int64.Type", "int64"),
         "m": ("Currency.Type", "decimal"), "d": ("type date", "dateTime")}

TABLES = {
    "Supplier": ("One row per supplier.", [
        ("Supplier ID", "s"), ("Supplier Name", "s"), ("Payment Terms Days", "i")
    ], [
        ("SUP-101", "Contoso Office Supplies", 30),
        ("SUP-102", "Fabrikam Packaging", 45),
    ]),
    "Purchase Order": ("One row per purchase order; only approved lines authorize invoicing.", [
        ("PO Number", "s"), ("Order Status", "s")
    ], [
        ("PO-88213", "Open"), ("PO-88214", "Open"), ("PO-88215", "Open"),
    ]),
    "Purchase Order Line": ("One row per authorized purchase-order line.", [
        ("PO Line ID", "s"), ("PO Number", "s"), ("Item Description", "s"),
        ("Ordered Quantity", "i"), ("PO Unit Price USD", "m")
    ], [
        ("PO-88213-1", "PO-88213", "Ergonomic chairs", 10, 220),
        ("PO-88213-2", "PO-88213", "Notebooks", 25, 12),
        ("PO-88214-1", "PO-88214", "Shipping cartons", 100, 8),
        ("PO-88215-1", "PO-88215", "Packaging tape", 50, 9),
    ]),
    "Invoice": ("One row per invoice header. Header amounts are not line amounts. All amounts are USD.", [
        ("Invoice Number", "s"), ("Supplier ID", "s"), ("PO Number", "s"),
        ("Invoice Date", "d"), ("Due Date", "d"), ("Invoice Status", "s"),
        ("Subtotal USD", "m"), ("Tax USD", "m"), ("Shipping USD", "m"), ("Total USD", "m")
    ], [
        ("INV-4471", "SUP-101", "PO-88213", (2026, 12, 1), (2026, 12, 31), "HOLD", 4940, 419.90, 75, 5434.90),
        ("INV-4472", "SUP-102", "PO-88214", (2026, 12, 2), (2027, 1, 16), "APPROVED", 800, 68, 20, 888),
        ("INV-4473", "SUP-102", "PO-88215", (2026, 12, 3), (2027, 1, 17), "PAID", 450, 38.25, 15, 503.25),
    ]),
    "Invoice Line": ("One row per billed line. Blank matched PO line IDs mean no authorized match.", [
        ("Invoice Line ID", "s"), ("Invoice Number", "s"), ("Item Description", "s"),
        ("Billed Quantity", "i"), ("Billed Unit Price USD", "m"), ("Line Amount USD", "m"),
        ("Matched PO Line ID", "s"), ("Match Status", "s")
    ], [
        ("INV-4471-1", "INV-4471", "Ergonomic chairs", 10, 220, 2200, "PO-88213-1", "MATCHED"),
        ("INV-4471-2", "INV-4471", "Standing desks", 4, 610, 2440, None, "OFF_PO"),
        ("INV-4471-3", "INV-4471", "Notebooks", 25, 12, 300, "PO-88213-2", "MATCHED"),
        ("INV-4472-1", "INV-4472", "Shipping cartons", 100, 8, 800, "PO-88214-1", "MATCHED"),
        ("INV-4473-1", "INV-4473", "Packaging tape", 50, 9, 450, "PO-88215-1", "MATCHED"),
    ]),
    "Invoice Exception": ("One row per invoice exception. Holds are read-only recommendations.", [
        ("Exception ID", "s"), ("Invoice Number", "s"), ("Affected Invoice Line", "s"),
        ("Exception Type", "s"), ("Exception Status", "s"), ("Resolution Owner", "s"),
        ("Required Action", "s")
    ], [
        ("EXC-001", "INV-4471", "INV-4471-2", "OFF_PO_ITEM", "OPEN", "Buyer",
         "Approve the pending standing-desk PO amendment or resolve the line with AP before payment."),
    ]),
}

# Many-side first. Match and exception-line links are inactive to avoid two active filter paths.
RELATIONSHIPS = [
    ("Invoice", "Supplier ID", "Supplier", "Supplier ID", True),
    ("Invoice", "PO Number", "Purchase Order", "PO Number", True),
    ("Purchase Order Line", "PO Number", "Purchase Order", "PO Number", True),
    ("Invoice Line", "Invoice Number", "Invoice", "Invoice Number", True),
    ("Invoice Exception", "Invoice Number", "Invoice", "Invoice Number", True),
    ("Invoice Line", "Matched PO Line ID", "Purchase Order Line", "PO Line ID", False),
    ("Invoice Exception", "Affected Invoice Line", "Invoice Line", "Invoice Line ID", False),
]

MEASURES = {
    "Invoice": [
        ("Invoice Count", "COUNTROWS('Invoice')", "#,##0"),
        ("Invoice Total USD", "SUM('Invoice'[Total USD])", "$#,##0.00"),
        ("Held Invoice Total USD", """CALCULATE([Invoice Total USD], KEEPFILTERS('Invoice'[Invoice Status] = "HOLD"))""", "$#,##0.00"),
    ],
    "Invoice Line": [
        ("Off PO Line Total USD", """CALCULATE(SUM('Invoice Line'[Line Amount USD]), KEEPFILTERS('Invoice Line'[Match Status] = "OFF_PO"))""", "$#,##0.00"),
    ],
    "Invoice Exception": [
        ("Open Exception Count", """CALCULATE(COUNTROWS('Invoice Exception'), KEEPFILTERS('Invoice Exception'[Exception Status] = "OPEN"))""", "#,##0"),
    ],
}


def literal(value):
    if isinstance(value, tuple):
        return "#date(" + ", ".join(map(str, value)) + ")"
    if isinstance(value, str):
        return '"' + value.replace('"', '""') + '"'
    return "null" if value is None else str(value)


def table_definition(name, description, columns, rows):
    tmdl = [f"/// {description}", f"table '{name}'"]
    for measure, dax, fmt in MEASURES.get(name, []):
        tmdl.extend(["", f"\tmeasure '{measure}' = {dax}", f"\t\tformatString: {fmt}"])
    for index, (column, kind) in enumerate(columns):
        tmdl.extend(["", f"\tcolumn '{column}'", f"\t\tdataType: {TYPES[kind][1]}"])
        if index == 0:
            tmdl.append("\t\tisKey")
        if (column, kind) in (("Total USD", "m"), ("Line Amount USD", "m")):
            tmdl.append("\t\tisHidden")
        tmdl.extend(["\t\tsummarizeBy: none", f"\t\tsourceColumn: {column}"])
    query_rows = ", ".join("{" + ", ".join(map(literal, row)) + "}" for row in rows)
    headers = ", ".join(literal(column) for column, _ in columns)
    conversions = ", ".join("{" + literal(column) + ", " +
                            (TYPES[kind][0] if kind != "s" else "type text") + "}"
                            for column, kind in columns)
    tmdl.extend(["", f"\tpartition '{name}' = m", "\t\tmode: import", "\t\tsource =",
                 "\t\t\tlet", f"\t\t\t\tSource = #table({{{headers}}}, {{{query_rows}}}),",
                 f'\t\t\t\tTyped = Table.TransformColumnTypes(Source, {{{conversions}}}, "en-US")',
                 "\t\t\tin", "\t\t\t\tTyped"])
    return "\n".join(tmdl) + "\n"


def definition():
    files = {
        "definition.pbism": json.dumps({"version": "4.2", "settings": {}}),
        "definition/database.tmdl": "database\n\tcompatibilityLevel: 1702\n\tcompatibilityMode: powerBI\n",
        "definition/model.tmdl": "model Model\n\tculture: en-US\n\tsourceQueryCulture: en-US\n"
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tdiscourageImplicitMeasures\n\n"
        + "".join(f"ref table '{name}'\n" for name in TABLES),
    }
    for name, content in TABLES.items():
        files[f"definition/tables/{name}.tmdl"] = table_definition(name, *content)
    files["definition/relationships.tmdl"] = "\n".join(
        f"relationship {'b3ee5d19-01e0-4edd-adda-' + str(idx).zfill(12)}\n"
        + ("" if active else "\tisActive: false\n")
        + f"\tfromColumn: '{child}'.'{fk}'\n\ttoColumn: '{parent}'.'{pk}'\n"
        for idx, (child, fk, parent, pk, active) in enumerate(RELATIONSHIPS, 1)
    )
    return {"format": "TMDL", "parts": [
        {"path": path, "payloadType": "InlineBase64",
         "payload": base64.b64encode(content.encode()).decode()} for path, content in files.items()
    ]}


def request(resource, token, method="GET", body=None):
    if not resource.startswith(FABRIC + "/"):
        raise ValueError("Unexpected Fabric endpoint")
    req = Request(resource, None if body is None else json.dumps(body).encode(), {
        "Authorization": f"Bearer {token}", "Content-Type": "application/json",
        "x-ms-fabric-skill": "semantic-model-authoring"}, method=method)
    try:
        with urlopen(req, timeout=45) as response:
            data = response.read()
            return response.status, response.headers, json.loads(data) if data else None
    except HTTPError as exc:
        raise RuntimeError(f"Fabric {exc.code}: {exc.read().decode()}") from None


def items(token, workspace_id):
    url = f"{FABRIC}/v1/workspaces/{workspace_id}/items?type=SemanticModel"
    while url:
        _, _, page = request(url, token)
        yield from page["value"]
        url = page.get("continuationUri")


def payload(name):
    return {
        "displayName": name,
        "description": "Synthetic accounts payable and purchase-order matching.",
        "definition": definition(),
    }


def deploy(token, workspace_id, name):
    if any(item["displayName"] == name for item in items(token, workspace_id)):
        raise RuntimeError(f"{name} already exists; refusing to overwrite")
    url = f"{FABRIC}/v1/workspaces/{workspace_id}/semanticModels"
    status, headers, item = request(url, token, "POST", payload(name))
    if status == 202:
        op = f"{FABRIC}/v1/operations/{headers['x-ms-operation-id']}"
        for _ in range(24):
            time.sleep(int(headers.get("Retry-After", 5)))
            _, headers, state = request(op, token)
            if state["status"] == "Succeeded":
                item = next(x for x in items(token, workspace_id) if x["displayName"] == name)
                break
            if state["status"] in {"Failed", "Canceled", "Cancelled"}:
                raise RuntimeError(str(state))
        else:
            raise TimeoutError(f"Semantic model creation pending: {op}")
    print(json.dumps({"semanticModelId": item["id"], "name": name}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Publish a synthetic Power BI semantic model.")
    parser.add_argument("--workspace-id", type=UUID, help="Target Fabric workspace ID")
    parser.add_argument("--name", default=MODEL)
    parser.add_argument("--preview", action="store_true", help="Print the definition instead of publishing")
    args = parser.parse_args()
    if args.preview:
        print(json.dumps(payload(args.name), indent=2))
    else:
        if args.workspace_id is None:
            parser.error("--workspace-id is required unless using --preview")
        az = shutil.which("az")
        if not az:
            parser.error("Azure CLI is required to publish; install it and sign in first")
        token = subprocess.check_output([az, "account", "get-access-token", "--resource",
                                         FABRIC, "--query", "accessToken", "-o", "tsv"], text=True).strip()
        deploy(token, args.workspace_id, args.name)
