param(
    [string]$Source = "$env:LOCALAPPDATA\GhostRider\Base des outils web et des hébergeurs.accdb",
    [string]$Destination = "$PSScriptRoot\ressources\base_connaissance.json"
)
$ErrorActionPreference = 'Stop'
$connexion = New-Object System.Data.OleDb.OleDbConnection("Provider=Microsoft.ACE.OLEDB.16.0;Data Source=$Source;Mode=Read;")
try {
    $connexion.Open()
    $catalogue = [ordered]@{
        format = 1
        source = [IO.Path]::GetFileName($Source)
        sha256_source = (Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant()
        date_extraction = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ')
    }
    $requetes = [ordered]@{
        outils = 'SELECT id, outil, categorie, langage, site_officiel, date_releve FROM outils ORDER BY id'
        outils_versions = 'SELECT id, id_outil, branche, version, date_publication, date_releve FROM outils_versions ORDER BY id'
        hebergeurs = 'SELECT id, hebergeur, pays_siege, site_officiel, date_releve FROM hebergeurs ORDER BY id'
        hebergeurs_formules = 'SELECT id, id_hebergeur, formule, date_releve FROM hebergeurs_formules ORDER BY id'
    }
    foreach ($nom in $requetes.Keys) {
        $commande = $connexion.CreateCommand()
        $commande.CommandText = $requetes[$nom]
        $lecteur = $commande.ExecuteReader()
        try {
            $lignes = [Collections.Generic.List[object]]::new()
            while ($lecteur.Read()) {
                $ligne = [ordered]@{}
                for ($i=0; $i -lt $lecteur.FieldCount; $i++) {
                    $champ = $lecteur.GetName($i)
                    $valeur = $lecteur.GetValue($i)
                    if ($valeur -is [DBNull]) { $valeur = $null }
                    elseif ($valeur -is [DateTime]) { $valeur = $valeur.ToString('yyyy-MM-dd') }
                    elseif ($champ -eq 'id' -or $champ.StartsWith('id_')) { $valeur = [long]$valeur }
                    elseif ($champ -eq 'outil') { $valeur = $valeur -creplace '(?i)owncloud', 'OwnCloud' }
                    $ligne[$champ] = $valeur
                }
                $lignes.Add($ligne)
            }
            $catalogue[$nom] = $lignes.ToArray()
            Write-Output "$nom : $($lignes.Count) lignes"
        } finally { $lecteur.Close(); $commande.Dispose() }
    }
    # Contrôles avant remplacement du référentiel existant.
    foreach ($nom in $requetes.Keys) {
        $vus = @{}
        foreach ($ligne in $catalogue[$nom]) {
            if ($vus.ContainsKey($ligne.id)) { throw "Identifiant dupliqué dans $nom : $($ligne.id)" }
            $vus[$ligne.id] = $true
        }
    }
    foreach ($relation in @(@('outils','outils_versions','id_outil','version'), @('hebergeurs','hebergeurs_formules','id_hebergeur','formule'))) {
        $parents = @{}; $valeurs = @{}
        foreach ($ligne in $catalogue[$relation[0]]) { $parents[$ligne.id] = $true }
        foreach ($ligne in $catalogue[$relation[1]]) {
            $parent = $ligne[$relation[2]]; $valeur = $ligne[$relation[3]]
            if (-not $parents.ContainsKey($parent) -or [string]::IsNullOrWhiteSpace($valeur)) { throw "Relation invalide dans $($relation[1])" }
            $cle = "$parent|$valeur"
            if ($valeurs.ContainsKey($cle)) { throw "Valeur dupliquée dans $($relation[1]) : $cle" }
            $valeurs[$cle] = $true
        }
    }
    $json = ConvertTo-Json -InputObject $catalogue -Depth 6
    [IO.File]::WriteAllText($Destination, $json, [Text.UTF8Encoding]::new($false))
} finally { $connexion.Dispose() }
