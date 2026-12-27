# <img src="interface/ressources/Fantome.svg" alt="GhostRider blue ghost" width="40" height="40" align="top"> &nbsp;GhostRider

[Français](README.md) · **English**

GhostRider helps you organize the cleanup, monitoring and protection of websites.

It works on local copies of your websites and generates cleanup and protection commands, which you check and then run yourself on your remote servers.
It never takes any automatic action on your sites or hosting accounts.

GhostRider is completely free and open source, distributed under the [GPL v3 license](LICENSE).
It does not offer any subscription to third-party services.
Once you have downloaded the local copies of your sites, GhostRider can scan them without an internet connection.

GhostRider does not replace antivirus software: it comes in <i>after</i> a hack, or when you suspect one.
GhostRider does not replace an AI either, but it organizes the analysis and saves tokens.

Sorting suspicious, infected and whitelisted files step by step helps you trace the vulnerabilities and origins of the attacks, and GhostRider will suggest a fix.

<p align="center">
  <a href="https://www.youtube.com/watch?v=xcC_SsI0SfU"><img src="ressources/images/video.png" alt="Watch the GhostRider demo video on YouTube" width="640"></a>
</p>

Watch the videos (in French): [the full cleanup of a hacked Joomla site](https://www.youtube.com/watch?v=xcC_SsI0SfU) (2 min 45 s), or [the short version](https://www.youtube.com/shorts/uOWasUPTF10) (60 seconds).

## Contents

- [Getting started](#getting-started)
- [Language](#language)
- [Phantom zone](#phantom-zone)
- [Sites](#sites)
- [File scan](#file-scan)
- [Diagnostics](#diagnostics)
  - [Viewing the results](#viewing-the-results)
  - [Sending files to the whitelist](#sending-files-to-the-whitelist)
- [Cleanups](#cleanups)
- [Finding reports and settings](#finding-reports-and-settings)
- [Source code and precautions](#source-code-and-precautions)
- [Road map](#road-map)
- [License](#license)

## Getting started

Download [GhostRider.exe](https://github.com/georgie123/GhostRider/releases/latest/download/GhostRider.exe).

This is the only file you need. The first time it opens, it creates a local SQLite database to store your settings.

Run the executable. Your antivirus will probably block GhostRider, so you may need to allow it manually.

The screenshots in this guide show the main edition of GhostRider with a demo site.

## Language

GhostRider starts in French. To switch to English, choose **English** in the list at the bottom of the menu. The change applies immediately. The list is unavailable while a scan or a copy to the whitelist folder is in progress.

Some items stay in French in both languages: the reports, the scan log, error messages from the scan engine, and the names of the files and folders GhostRider creates.

## Phantom zone

Choose a *phantom zone*: a dedicated working folder that will hold the copies of the sites to scan, kept outside any cloud sync service and excluded from your antivirus.

Choose the **Whitelist folder** inside this zone, for example `_Whitelisted files`. It is shared by all sites, and the interface never empties it. The folders you select must already exist.

<p align="center">
  <a href="ressources/images/en/phantom-zone.png"><img src="ressources/images/en/phantom-zone.png" alt="Phantom zone page with the working folder and the whitelist folder" width="800"></a>
</p>

## Sites

Click **Add a site**, fill in **Site name (customizable)** and choose its local copy in the phantom zone, for example `_Test site`. These are the only two required fields, shown on the same row.

Under **Details**, you can also fill in **Tool** and **Version** on the left, then **Host**, **Plan** and **SSH access** (Yes or No) on the right. Choose the tool before its version, and the host before its plan. Type in a list to filter its entries. An empty field shows **Not specified**, or a prompt to choose the tool or host first. These fields are optional and describe the site: the interface always runs the ScanPur scan, and setting **SSH access** to **No** does not prevent commands from being generated. Click **Save settings**.

All sites use the shared folders of the *phantom zone*.

<p align="center">
  <a href="ressources/images/en/sites.png"><img src="ressources/images/en/sites.png" alt="Sites page with the folder and details of the test site" width="800"></a>
</p>

## File scan

Select a saved site, then click **Run scan**. Only one scan runs at a time: wait for it to finish before starting another or closing the window.

Starting a scan clears the **Whitelist** selection, and the results are reloaded when it finishes. A scan and a copy to the whitelist folder cannot run at the same time: wait for one to finish before starting the other.

<p align="center">
  <a href="ressources/images/en/scan.png"><img src="ressources/images/en/scan.png" alt="File scan page after scanning the test site, with the scan log in French" width="800"></a>
</p>

## Diagnostics

### Viewing the results

Choose a site in the **Results** card. If only one site has diagnostics, it is selected automatically; otherwise the list first shows **Choose a site**. The **Diagnostics folder** line shows the site's shared folder. The page reads the two result workbooks from the scan, in this order:

- **Suspicious file management**: **Whitelist**, **Suspicious file** and **Whitelist destination path**, from the suspicious file management workbook. Only the checkboxes can be changed.
- **Report**: **Type**, **Category** and **Path**, from the Excel report, read only.

Click **Refresh** to reload the results, for example after a scan or after closing a workbook in Excel. Returning to the page also refreshes it. Each table reports when its own workbook is missing, empty, invalid or inaccessible, without hiding the other table or the cards. Switching sites immediately clears the previous site's results. Refreshing keeps your sort order and returns both tables to their first page.

### Sending files to the whitelist

Select files in the **Whitelist** column, then click **Send to whitelist** at the bottom left of the **Suspicious file management** table. Files stay selected when you change page or sort order, and the whole selection is sent, including pages not currently shown. Refreshing or switching sites clears the selection. The button is disabled when nothing usable is selected. The page controls are at the bottom right of each table.

Before you confirm, make sure the files are harmless: that check is up to you.

<p align="center">
  <a href="ressources/images/en/diagnostics.png"><img src="ressources/images/en/diagnostics.png" alt="Diagnostics page with one file selected for whitelisting and the File scan report" width="800"></a>
</p>

## Cleanups

Choose a site, select the files you want and click **Generate cleanup script**. All selected files are included, even those on other pages after sorting. The button is disabled when nothing is selected. Refreshing, switching sites or starting a scan clears the selection. You cannot generate a script during a scan or a copy to the whitelist folder.

<p align="center">
  <a href="ressources/images/en/cleanups.png"><img src="ressources/images/en/cleanups.png" alt="Cleanups page with one file selected for the cleanup script" width="800"></a>
</p>

The button creates `Scan fichiers - Nettoyage.ztxt` in the results folder. Invalid paths and protected files, including `.htaccess` files, are excluded.

Open the file and run its block in a Bash terminal connected over SSH, at the root of the remote site. The block starts with a dry run, then asks you to type **CONFIRM** before it moves the files to the remote quarantine. The script uses the interface language at the time it was generated: a script generated in French asks for **CONFIRMER** instead. GhostRider keeps the cleanup batch linked to the site.

Excerpt from the script generated for two files. The `# […]` lines stand for the parts left out:

```bash
# FILE SCAN CLEANUP SELECTION
# QUARANTINE: NOTHING IS DELETED DIRECTLY

CHEMIN_SITE="$PWD"
DOSSIER_QUARANTAINE="$HOME/Quarantaine Ghostrider $(date '+%Y-%m-%d - %H-%M-%S')"

ELEMENTS=(
    66dbb0975findex.php
    media/plg_editors_tinymce/js/btEFq.php
)

# […]

if [[ "$MODE_EXECUTION" == "oui" ]]; then
    read -r -p "Type CONFIRM to move these items to quarantine: " REPONSE < /dev/tty
    if [[ "$REPONSE" != "CONFIRM" ]]; then
        echo "Canceled."
        exit 0
    fi

# […]

        if mv -- "$CHEMIN_RELATIF" "$DOSSIER_QUARANTAINE/$CHEMIN_RELATIF" 2>/dev/null; then
            journaliser "[MOVED TO QUARANTINE] $CHEMIN_RELATIF"
```

Once you have run the block, go back to **Cleanups** and choose **Confirm SSH cleanup**. GhostRider uses the original selection and quarantines the matching files in the local copy. The dialog shows the site, the local copy and the files involved.

To run the block later, leave the batch pending. It is still there after you close GhostRider. If you change your mind and have not run the block, choose **Cancel batch**. You can generate a new script and scan the same site again once the batch is closed.

The **Local quarantine** list shows the files that were moved. Select a row and choose **Restore file** to put it back in its original location. If a file already exists there, nothing is restored and GhostRider keeps both files. Run a new scan whenever you want updated diagnostics.

## Finding reports and settings

Reports are saved in the phantom zone, in a subfolder of `site folder name - Diagnostics`. The cache stays directly in that diagnostics folder. Any results already at its root are left in place.

The main files keep their French names:

| File | Contents |
|---|---|
| `Scan fichiers - Rapport Analyse.xlsx` and `.txt` | Scan report |
| `_Fichiers Suspects Gestion Scan fichiers.xlsx` | Suspicious file management workbook |
| `Scan fichiers - Nettoyage.ztxt` | Cleanup script |

The path of the results folder appears as soon as a scan starts, below the **Run scan** button and the scan status, just above **Full log**.

In the results folder used by the version you are running, outputs with an old name are kept in an archive subfolder. Scan folders that you renamed to keep them are not searched.

A **LIGNE LONGUE — À VÉRIFIER** alert ("long line — to check") is a low-priority hint that deserves a look. On its own, it is not enough to identify a backdoor or to suggest quarantine. Use the copies and the management workbook for this review. The interface never runs the suggested cleanup commands.

The full output of each scan is kept in `%LOCALAPPDATA%\GhostRider\journaux\`. The built-in console shows the last 3,000 lines.

Your settings are stored in `%LOCALAPPDATA%\GhostRider\GhostRider.db`, wherever the `.exe` is located. The interface creates this database if it does not exist and keeps existing data. Moving the `.exe` does not move your settings. The language choice is stored in `interface.json`, in the same folder.

## Source code and precautions

All of the code is available, including the interface build and the [standalone mode](ressources/MODE_AUTONOME.md) (in French).

Use the [standalone mode](ressources/MODE_AUTONOME.md) (in French) with care. It is mainly meant for improving the main scan by testing custom scans, but it can also serve as a starting point for building your own scanner.

Some features of the interface and the standalone mode are still being tested, notably the generation of SQL commands to clean up and lock sensitive tables. The interface says so where this applies and, as with every other feature, none of these commands is run automatically.

## Road map

Planned developments are listed in the [road map of the French README](README.md#road-map) (in French).

## License

Copyright (C) 2026 georgie123

GhostRider is distributed under the [GNU GPL v3 license](LICENSE), without any warranty.
