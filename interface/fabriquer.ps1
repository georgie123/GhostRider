param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
$dossierInterface = $PSScriptRoot
Push-Location $dossierInterface
try {
    # Windows PowerShell 5 traite les journaux stderr comme des erreurs natives.
    # Le code de sortie reste le critère d'échec de PyInstaller.
    $ErrorActionPreference = 'Continue'
    & $Python -B -m PyInstaller --noconfirm --clean --distpath "$dossierInterface/dist" --workpath "$dossierInterface/build" "$dossierInterface/GestionPiratageV2.spec"
    $codeFabrication = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($codeFabrication -ne 0) { throw 'La fabrication de l’exécutable a échoué.' }
} finally {
    Pop-Location
}
