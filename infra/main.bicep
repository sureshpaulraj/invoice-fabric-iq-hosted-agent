targetScope = 'subscription'

@minLength(1)
@maxLength(60)
param environmentName string

param location string
param principalId string
@allowed(['User', 'ServicePrincipal', 'Group'])
param principalType string

param modelName string
param modelVersion string
param modelDeploymentName string
param modelSku string
@minValue(1)
param modelCapacity int

var suffix = uniqueString(subscription().id, location, environmentName)
var tags = {
  'azd-env-name': environmentName
}

resource demoRg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: 'rg-${environmentName}-${suffix}'
  location: location
  tags: tags
}

module foundry './modules/foundry.bicep' = {
  name: 'invoice-foundry-${suffix}'
  scope: demoRg
  params: {
    name: 'invoice-${suffix}'
    location: location
    tags: tags
    principalId: principalId
    principalType: principalType
    modelName: modelName
    modelVersion: modelVersion
    modelDeploymentName: modelDeploymentName
    modelSku: modelSku
    modelCapacity: modelCapacity
  }
}

output AZURE_RESOURCE_GROUP string = demoRg.name
output AZURE_TENANT_ID string = tenant().tenantId
output AZURE_AI_ACCOUNT_NAME string = foundry.outputs.accountName
output AZURE_AI_PROJECT_NAME string = foundry.outputs.projectName
output AZURE_AI_PROJECT_ID string = foundry.outputs.projectId
output AZURE_AI_PROJECT_ENDPOINT string = foundry.outputs.projectEndpoint
output FOUNDRY_PROJECT_ENDPOINT string = foundry.outputs.projectEndpoint
output AZURE_AI_MODEL_DEPLOYMENT_NAME string = modelDeploymentName
output AZURE_APPLICATION_INSIGHTS_RESOURCE_ID string = foundry.outputs.appInsightsId
output AZURE_LOG_ANALYTICS_WORKSPACE_RESOURCE_ID string = foundry.outputs.workspaceId
