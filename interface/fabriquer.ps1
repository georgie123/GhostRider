param(
    [string]$Python = 'python',
    [ValidateSet('stable', 'dev')][string]$Profil = 'stable'
)
$ErrorActionPreference = 'Stop'
$dossierInterface = $PSScriptRoot
$profilPrecedent = $env:GHOSTRIDER_PROFIL
$Profil = $Profil.ToLowerInvariant()
Push-Location $dossierInterface
try {
    $env:GHOSTRIDER_PROFIL = $Profil
    # Windows PowerShell 5 traite les journaux stderr comme des erreurs natives.
    # Le code de sortie reste le critère d'échec de PyInstaller.
    $ErrorActionPreference = 'Continue'
    & $Python -B -m PyInstaller --noconfirm --clean --distpath "$dossierInterface/dist" --workpath "$dossierInterface/build/$Profil" "$dossierInterface/GhostRider.spec"
    $codeFabrication = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($codeFabrication -ne 0) { throw "La fabrication de l’exécutable a échoué." }
} finally {
    $env:GHOSTRIDER_PROFIL = $profilPrecedent
    Pop-Location
}
