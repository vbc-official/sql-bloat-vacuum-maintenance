<#
.SYNOPSIS
PowerShell runner for standalone skill repository sql-bloat-vacuum-maintenance.
#>
[CmdletBinding()]
param(
    [ValidateSet('Info', 'Checklist', 'Template', 'Validate', 'InstallLocal')]
    [string]$Mode = 'Info',
    [string]$Path = '',
    [string]$TargetDir = '.agents/skills/sql-bloat-vacuum-maintenance'
)

$ErrorActionPreference = 'Stop'
$SkillId = '073'
$SkillSlug = 'sql-bloat-vacuum-maintenance'
$RepoUrl = 'https://github.com/vbc-official/sql-bloat-vacuum-maintenance.git'

$RequiredInputs = @(
    @{ Field = 'Table Bloat & Activity Stats'; Detail = 'Output from pg_stat_user_tables (n_live_tup, n_dead_tup, last_autovacuum) and pgstattuple/bloat estimate.' },
    @{ Field = 'XID Age Metrics'; Detail = 'SELECT datname, age(datfrozenxid) FROM pg_database; and top tables by age(relfrozenxid).' },
    @{ Field = 'Blocker Diagnostics'; Detail = 'Long-running transactions, idle-in-transaction sessions, or inactive replication slots.' },
    @{ Field = 'Storage & Maintenance Window'; Detail = 'Available free disk space (pg_repack/VACUUM FULL needs ~2x table size) and IOPS headroom.' }
)
$Checklist = @(
    'Blocker audit (long transactions, inactive replication slots).',
    'Per-table ALTER TABLE ... SET (autovacuum_...) DDL for high-churn tables.',
    'Online bloat-reclamation plan (pg_repack / REINDEX CONCURRENTLY) with disk-space check.',
    'Monitoring alerts for n_dead_tup ratio and age(datfrozenxid).'
)

switch ($Mode) {
    'Info' {
        [PSCustomObject]@{
            Id = $SkillId
            Slug = $SkillSlug
            Title = 'Managing PostgreSQL Autovacuum, Table Bloat, and XID Wraparound'
            Category = 'Database & SQL Engineering'
            RequiredInputs = $RequiredInputs.Count
            ChecklistItems = $Checklist.Count
            CloneCommand = "git clone $RepoUrl $TargetDir"
        } | Format-List
    }
    'Checklist' {
        for ($i = 0; $i -lt $Checklist.Count; $i++) {
            Write-Output ("{0}. [ ] {1}" -f ($i + 1), $Checklist[$i])
        }
    }
    'Template' {
        $outPath = if ($Path) { $Path } else { "$SkillSlug-input.json" }
        $tpl = [ordered]@{}
        foreach ($item in $RequiredInputs) { $tpl[$item.Field] = '' }
        $tpl | ConvertTo-Json -Depth 4 | Set-Content -Path $outPath -Encoding UTF8
        Write-Output "Created template at $outPath"
    }
    'Validate' {
        if (-not $Path -or -not (Test-Path $Path)) { throw "Provide an existing JSON file via -Path." }
        $payload = Get-Content -Path $Path -Raw -Encoding UTF8 | ConvertFrom-Json
        $missing = @()
        $present = @()
        foreach ($item in $RequiredInputs) {
            $f = $item.Field
            $val = $payload.$f
            if ($null -eq $val -or [string]::IsNullOrWhiteSpace([string]$val)) { $missing += $f } else { $present += $f }
        }
        [PSCustomObject]@{ Skill = $SkillSlug; Ready = ($missing.Count -eq 0); Present = $present; Missing = $missing } | ConvertTo-Json -Depth 4
        if ($missing.Count -gt 0) { exit 2 }
    }
    'InstallLocal' {
        git clone $RepoUrl $TargetDir
    }
}
