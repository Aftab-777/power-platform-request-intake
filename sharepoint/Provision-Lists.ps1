<#
.SYNOPSIS
    Creates the RequestCategories and ServiceRequests lists from list-schema.json
    and loads the starter categories from categories.csv.

.DESCRIPTION
    Requires PowerShell 7.4+ and PnP.PowerShell 2.x or later:
        Install-Module PnP.PowerShell -Scope CurrentUser

    PnP.PowerShell needs an Entra ID app registration in your tenant. Register one once with:
        Register-PnPEntraIDAppForInteractiveLogin -ApplicationName "PnP Request Intake" -Tenant <tenant>.onmicrosoft.com
    and pass the resulting client ID to -ClientId.

    The script is safe to re-run: existing lists and fields are left in place.

.EXAMPLE
    ./Provision-Lists.ps1 -SiteUrl https://contoso.sharepoint.com/sites/ServiceDesk -ClientId 00000000-0000-0000-0000-000000000000
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $SiteUrl,
    [Parameter(Mandatory)] [string] $ClientId,
    [switch] $SkipSeed
)

$ErrorActionPreference = 'Stop'
$schema = Get-Content -Raw -Path (Join-Path $PSScriptRoot 'list-schema.json') | ConvertFrom-Json

Connect-PnPOnline -Url $SiteUrl -ClientId $ClientId -Interactive

function Ensure-List([string] $Title, [string] $Description) {
    $list = Get-PnPList -Identity $Title -ErrorAction SilentlyContinue
    if (-not $list) {
        Write-Host "Creating list $Title"
        $list = New-PnPList -Title $Title -Template GenericList -OnQuickLaunch
        Set-PnPList -Identity $Title -Description $Description -EnableVersioning $true | Out-Null
    }
    return $list
}

function Ensure-Field($List, $Field) {
    if ($Field.builtIn) {
        Set-PnPField -List $List.Title -Identity $Field.internalName -Values @{ Title = $Field.displayName; Required = [bool]$Field.required } | Out-Null
        return
    }
    $existing = Get-PnPField -List $List.Title -Identity $Field.internalName -ErrorAction SilentlyContinue
    if ($existing) { Write-Host "  Field $($Field.internalName) already exists"; return }

    Write-Host "  Adding field $($Field.internalName) ($($Field.type))"
    $required = if ($Field.required) { 'TRUE' } else { 'FALSE' }
    switch ($Field.type) {
        'Lookup' {
            $target = Get-PnPList -Identity $Field.lookupList
            $xml = "<Field Type='Lookup' DisplayName='$($Field.displayName)' Name='$($Field.internalName)' StaticName='$($Field.internalName)' List='{$($target.Id)}' ShowField='$($Field.showField)' Required='$required' Indexed='TRUE' />"
            Add-PnPFieldFromXml -List $List.Title -FieldXml $xml | Out-Null
        }
        'DateTime' {
            $format = if ($Field.dateOnly) { 'DateOnly' } else { 'DateTime' }
            $xml = "<Field Type='DateTime' DisplayName='$($Field.displayName)' Name='$($Field.internalName)' StaticName='$($Field.internalName)' Format='$format' Required='$required' />"
            Add-PnPFieldFromXml -List $List.Title -FieldXml $xml | Out-Null
        }
        'User' {
            $xml = "<Field Type='User' DisplayName='$($Field.displayName)' Name='$($Field.internalName)' StaticName='$($Field.internalName)' UserSelectionMode='PeopleOnly' Required='$required' />"
            Add-PnPFieldFromXml -List $List.Title -FieldXml $xml | Out-Null
        }
        'Currency' {
            $xml = "<Field Type='Currency' DisplayName='$($Field.displayName)' Name='$($Field.internalName)' StaticName='$($Field.internalName)' LCID='4105' Decimals='2' Min='0' Required='$required' />"
            Add-PnPFieldFromXml -List $List.Title -FieldXml $xml | Out-Null
        }
        default {
            $params = @{
                List             = $List.Title
                DisplayName      = $Field.displayName
                InternalName     = $Field.internalName
                Type             = $Field.type
                Required         = [bool]$Field.required
                AddToDefaultView = $true
            }
            if ($Field.choices) { $params.Choices = [string[]]$Field.choices }
            Add-PnPField @params | Out-Null
        }
    }
    if ($Field.PSObject.Properties.Name -contains 'default') {
        Set-PnPField -List $List.Title -Identity $Field.internalName -Values @{ DefaultValue = [string]$Field.default } | Out-Null
    }
}

# Lists are created in schema order so the lookup target exists first.
foreach ($listDef in $schema.lists) {
    $list = Ensure-List $listDef.title $listDef.description
    foreach ($field in $listDef.fields) { Ensure-Field $list $field }
}

# Index the columns the app and flows filter on, so views and queries stay delegable past 5,000 items.
foreach ($name in 'Status', 'RequestedBy', 'DueDate') {
    Set-PnPField -List 'ServiceRequests' -Identity $name -Values @{ Indexed = $true } | Out-Null
}

if (-not $SkipSeed) {
    $existing = @(Get-PnPListItem -List 'RequestCategories' -PageSize 500 | ForEach-Object { $_['Title'] })
    foreach ($row in Import-Csv (Join-Path $PSScriptRoot 'categories.csv')) {
        if ($existing -contains $row.Title) { continue }
        Write-Host "Adding category $($row.Title)"
        Add-PnPListItem -List 'RequestCategories' -Values @{
            Title             = $row.Title
            OwnerEmail        = $row.OwnerEmail
            TargetDays        = [int]$row.TargetDays
            RequiresApproval  = [System.Convert]::ToBoolean($row.RequiresApproval)
            ApprovalThreshold = [decimal]$row.ApprovalThreshold
            ApproverEmail     = $row.ApproverEmail
            IsActive          = [System.Convert]::ToBoolean($row.IsActive)
        } | Out-Null
    }
}

Write-Host 'Done. Replace the example contoso.example addresses in RequestCategories with real mailboxes.'
