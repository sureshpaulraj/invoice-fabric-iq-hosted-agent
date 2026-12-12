Invoice Fabric IQ hosted agent
==============================

A read-only invoice demo: Foundry Playground to Python hosted agent to Foundry
Toolbox to published Fabric Data Agent to Fabric IQ ontology to Power BI semantic
model. GPT-4.1 handles tool selection and answer synthesis. Application Insights
stores traces and logs. See the `architecture source <docs/architecture.mmd>`_.
This is separate from the Teams/A2A Invoice Orchestrator demo.

What is included
----------------

* Python hosted agent, Azure Developer CLI manifest, and pinned dependencies.
* Synthetic accounts-payable data embedded in a Power BI TMDL model builder.
* Steps to generate the ontology and publish its Fabric Data Agent.
* A Foundry Toolbox template, delegated authentication setup, and App Insights setup.

1. Prepare Fabric
-----------------

Use an existing Fabric workspace that supports ontology and Fabric Data Agent.
The signed-in Azure CLI user must be authorized to create the semantic model in
that workspace. Authenticate in the intended tenant, then run:

.. code-block:: powershell

   python .\fabric\publish_semantic_model.py --workspace-id <workspace-id>

Refresh the new **Invoice Operations Demo** semantic model once in Fabric. Then
follow `the ontology and Data Agent setup <fabric/ontology-and-data-agent.rst>`_.

2. Connect Foundry Toolbox
-------------------------

Use an existing Foundry project in the same Entra tenant, with hosted agent
support and a GPT-4.1 deployment. In **Build > Tools > Connect a tool** choose
**Fabric IQ (OneLake Catalog)** and select the published Data Agent. Use delegated
**UserEntraToken** authentication, not an API key. The connection target and
audience come from `OneLake endpoint discovery
<https://learn.microsoft.com/en-us/fabric/onelake/table-apis/endpoint-discovery-api>`_.
The user's Fabric permissions govern access to the agent, ontology and source
model; the runtime identity authenticates separately to Foundry Toolbox.

Add the Fabric IQ connection to a toolbox named **invoice-operations-tools** and
publish it. For the CLI alternative, copy `the Toolbox template
<foundry/toolbox.example.yaml>`_ to an ignored ``toolbox.local.yaml``, fill in the
connection resource ID and the discovered MCP endpoint, then run:

.. code-block:: powershell

   azd ai toolbox create invoice-operations-tools --from-file .\toolbox.local.yaml --project-endpoint $ProjectEndpoint

3. Deploy the hosted agent
--------------------------

Use Azure Developer CLI with the Microsoft Foundry extensions. Set
``$ProjectEndpoint``, ``$ProjectId`` (ARM resource ID), ``$SubscriptionId``,
``$TenantId``, ``$Location`` (ARM region), and ``$ModelDeployment`` (deployment
name) in your local shell. Do not copy deployment values into Git.

.. code-block:: powershell

   azd env new invoice-demo
   azd env set AZURE_SUBSCRIPTION_ID $SubscriptionId
   azd env set AZURE_TENANT_ID $TenantId
   azd env set AZURE_LOCATION $Location
   azd env set AZURE_AI_PROJECT_ID $ProjectId
   azd env set AZURE_AI_PROJECT_ENDPOINT $ProjectEndpoint
   azd env set FOUNDRY_PROJECT_ENDPOINT $ProjectEndpoint
   azd env set AZURE_AI_MODEL_DEPLOYMENT_NAME $ModelDeployment
   azd env set TOOLBOX_NAME invoice-operations-tools
   azd deploy invoice-fabric-iq

In Foundry, open the hosted agent's Playground and submit the prompt from the
Fabric setup. Confirm that the Fabric Data Agent tool was called and the answer
identifies the synthetic off-PO line.

4. Configure telemetry
----------------------

Connect a workspace-based Application Insights component to the Foundry project
using **Project managed identity**, following the `Entra trace ingestion guide
<https://learn.microsoft.com/en-us/azure/foundry/observability/how-to/trace-ingestion-entra-authentication>`_.
For Entra-only ingestion, assign **Monitoring Metrics Publisher** to both the
project managed identity and the deployed hosted agent identity at the
Application Insights component scope. A successful response does not prove that
the hosted SDK exported telemetry: if the log stream shows a telemetry HTTP
403, check the hosted identity's assignment and confirm a fresh trace after
propagation.

Data and source
---------------

All invoice rows are synthetic. Do not check in runtime ``.env`` files, local
Azure state, trace exports, credentials, or live Fabric item definitions.
The hosted app is adapted from the `MIT-licensed Microsoft Foundry Toolbox sample
<https://github.com/microsoft-foundry/foundry-samples/tree/main/samples/python/hosted-agents/agent-framework/responses/04-foundry-toolbox>`_.
