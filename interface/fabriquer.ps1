param(
    [string]$Python = 'python',
    [ValidateSet('stable', 'dev')][string]$Profil = 'stable'
)
$ErrorActionPreference = 'Stop'
$dossierInterface = $PSScriptRoot
$profilPrecedent = $env:GHOSTRIDER_PROFIL
$cheminsPrecedents = $env:PATH
# Résoudre l’interpréteur avant de restreindre PATH.
$Python = (Get-Command $Python -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
$Profil = $Profil.ToLowerInvariant()
Push-Location $dossierInterface
try {
    $env:GHOSTRIDER_PROFIL = $Profil
    # Ne pas embarquer les bibliothèques d’autres logiciels installés sur le poste.
    $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
    # Windows PowerShell 5 traite les journaux stderr comme des erreurs natives.
    # Le code de sortie reste le critère d'échec de PyInstaller.
    $ErrorActionPreference = 'Continue'
    & $Python -B -m PyInstaller --noconfirm --clean --distpath "$dossierInterface/dist" --workpath "$dossierInterface/build/$Profil" "$dossierInterface/GhostRider.spec"
    $codeFabrication = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($codeFabrication -ne 0) { throw "La fabrication de l’exécutable a échoué." }
} finally {
    $env:GHOSTRIDER_PROFIL = $profilPrecedent
    $env:PATH = $cheminsPrecedents
    Pop-Location
}
