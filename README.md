# Invoice Fabric IQ hosted agent

A read-only invoice demo built with Microsoft Foundry and Fabric IQ. The Python hosted agent calls a published Fabric Data Agent through Foundry Toolbox. The Data Agent uses an invoice ontology backed by a synthetic Power BI semantic model.

## Architecture

![Foundry Playground calls the hosted agent, which uses Toolbox to reach the Fabric Data Agent, invoice ontology, and Power BI semantic model. The diagram also shows GPT-4.1, Application Insights, and the six invoice entities.](docs/architecture.png)

[Full-size PNG](docs/architecture.png) · [Mermaid source](docs/architecture.mmd)

## What's included

- Python hosted agent, Azure Developer CLI manifest, and pinned dependencies.
- [Bicep infrastructure](infra/main.bicep) for a dedicated Foundry project, model deployment, and Entra-authenticated monitoring.
- Synthetic accounts-payable data embedded in a Power BI TMDL model builder.
- Setup for the Fabric IQ ontology, Fabric Data Agent, Toolbox, delegated authentication, and Application Insights.

## 1. Prepare Fabric

Use an existing Fabric workspace that supports ontology and Fabric Data Agent. Authenticate the Azure CLI in the intended tenant with an account that can create a semantic model in that workspace:

```powershell
python .\fabric\publish_semantic_model.py --workspace-id <workspace-id>
```

Refresh the new **Invoice Operations Demo** semantic model once in Fabric. Then follow the [ontology and Data Agent setup](fabric/ontology-and-data-agent.rst).

## 2. Provision Azure and connect Foundry Toolbox

To create a **new** environment, install Azure Developer CLI with the Microsoft Foundry extensions. Set `$SubscriptionId` and `$Location` in your shell. Choose a region that supports Foundry hosted agents and has quota for the selected model. The provisioning identity needs permission to create the resource group, deploy resources, and assign Azure roles.

```powershell
azd env new invoice-demo
azd env set AZURE_SUBSCRIPTION_ID $SubscriptionId
azd env set AZURE_LOCATION $Location
azd provision --preview
azd provision
```

`azd provision` creates a dedicated resource group, a Foundry account and project, a model deployment, Log Analytics, and an Application Insights connection. It stores the project endpoint, model deployment name, and monitoring resource IDs in the local azd environment. It does not create Fabric items or the Toolbox. The default model is GPT-4.1 (`2025-04-14`, `GlobalStandard`, capacity `1`); override it with the `INVOICE_MODEL_*` settings listed in [main.parameters.json](infra/main.parameters.json). This template is for a demo with public Azure endpoints and Entra-only authentication; it does not configure private networking. Model usage and telemetry can incur charges.

If reusing an existing Foundry project, **skip `azd provision`** and use the existing-project settings below.

In the Foundry project in the same Entra tenant as Fabric, open **Build > Tools > Connect a tool**, choose **Fabric IQ (OneLake Catalog)** and select the published Data Agent. The person creating the connection needs **Foundry Project Manager** or equivalent connection-write permissions; Bicep assigns **Foundry User** for agent deployment, not connection administration. Use delegated `UserEntraToken` authentication, not an API key. The connection target and audience come from [OneLake endpoint discovery](https://learn.microsoft.com/en-us/fabric/onelake/table-apis/endpoint-discovery-api).

The signed-in user's Fabric permissions govern access to the Data Agent, ontology, and source model. The hosted agent's identity authenticates separately to Foundry Toolbox.

Add the Fabric IQ connection to a toolbox named `invoice-operations-tools` and publish it. For the CLI alternative, copy the [Toolbox template](foundry/toolbox.example.yaml) to an ignored `toolbox.local.yaml`, fill in the connection resource ID and the discovered MCP endpoint, and set `$ProjectEndpoint` to the Foundry project URL before running:

```powershell
azd ai toolbox create invoice-operations-tools --from-file .\toolbox.local.yaml --project-endpoint $ProjectEndpoint
```

## 3. Deploy the hosted agent

If you provisioned with Bicep in step 2, the project and model settings are already set; skip directly to the deploy commands. For an **existing project**, use a separate azd environment. Set `$ProjectEndpoint`, `$ProjectId` (ARM resource ID), `$SubscriptionId`, `$TenantId`, `$Location` (ARM region), and `$ModelDeployment` (deployment name) in your local shell. Do not copy deployment values into Git.

```powershell
azd env new invoice-existing
azd env set AZURE_SUBSCRIPTION_ID $SubscriptionId
azd env set AZURE_TENANT_ID $TenantId
azd env set AZURE_LOCATION $Location
azd env set AZURE_AI_PROJECT_ID $ProjectId
azd env set AZURE_AI_PROJECT_ENDPOINT $ProjectEndpoint
azd env set FOUNDRY_PROJECT_ENDPOINT $ProjectEndpoint
azd env set AZURE_AI_MODEL_DEPLOYMENT_NAME $ModelDeployment
```

With the intended azd environment selected:

```powershell
azd env set TOOLBOX_NAME invoice-operations-tools
azd deploy invoice-fabric-iq
```

In the hosted agent's Foundry Playground, ask:

> Why is invoice INV-4471 on hold? Identify the PO, the off-PO amount, and who needs to resolve it.

Confirm that the agent calls the Fabric Data Agent and returns the synthetic standing-desk exception: **$2,440** not covered by **PO-88213**, with the **buyer** as the resolution owner.

## 4. Configure telemetry

The Bicep path connects workspace-based Application Insights and assigns **Monitoring Metrics Publisher** to the project managed identity. For an existing project without monitoring, connect a component using **Project managed identity**, following the [Entra trace ingestion guide](https://learn.microsoft.com/en-us/azure/foundry/observability/how-to/trace-ingestion-entra-authentication).

After deploying the hosted agent, assign **Monitoring Metrics Publisher** to its agent identity at the Application Insights component scope. The identity is not available during Bicep provisioning. If the hosted log stream shows a telemetry HTTP `403` even though the agent responds, check that assignment, then look for a fresh trace after it propagates.

## Data and source

All invoice rows are synthetic. Do not commit runtime `.env` files, local Azure state, trace exports, credentials, or live Fabric item definitions. The hosted app is adapted from the [MIT-licensed Microsoft Foundry Toolbox sample](https://github.com/microsoft-foundry/foundry-samples/tree/main/samples/python/hosted-agents/agent-framework/responses/04-foundry-toolbox).
