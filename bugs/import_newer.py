"""Adds bugs that people reported after 18 December 2026.

The AI may have read about older bugs while it was trained. It cannot have read about these.

    python -m bugs.import_newer
"""

import hashlib

from bugs.fetch import download, download_report, report_sha256, save

GITHUB = "https://github.com/"
F_DROID = "https://f-droid.org/repo/"
NEWER = [
    ("catima-3484", "CatimaLoyalty/Android", "v2.46.1/app-foss-release.apk"),
    ("leanfiles-11", "LeanBitLab/LeanFiles", "v0.1.4/app-universal-release.apk"),
    ("floatingtimer-71", "tberghuis/FloatingCountdownTimer", "v1.52.0/app-release.apk"),
    ("exif-eraser-152", "Tommy-Geenexus/exif-eraser", "v6.5.1/app-release.apk"),
    ("wadbs-72", "Smooth-E/wireless-adb-switch", "v1.3/wadbs-v1.3.apk"),
    ("zenith-153", "1372Slash/Zenith", "v1.6.7/Zenith-full-1.6.7.apk"),
    ("sms-ie-400", "tmo1/sms-ie", "v2.13.0/com.github.tmo1.sms_ie-v2.13.0-standard-release.apk"),
    ("keepassdroid-562", "bpellin/keepassdroid", "v2.8.1/app-general-release.apk"),
    ("markor-2999", "gsantner/markor", "v2026.10.0/net.gsantner.markor-v164-2026.10.0-flavorDefault-release.apk"),
    ("markor-3000", "gsantner/markor", "v2026.10.0/net.gsantner.markor-v164-2026.10.0-flavorDefault-release.apk"),
    ("cash-on-track-3", "Ethanscharlie/Cash-On-Track", "v1.0.1/cash-on-track.apk"),
    ("episteme-664", "Aryan-Raj3112/episteme", "v1.0.62-oss/Episteme-oss-v1.0.62-oss-release.apk"),
    ("fossify-documents-163", "FossifyOrg/Documents", "1.2.2/documents-30-foss-release.apk"),
    ("suntimes-1007", "forrestguice/SuntimesWidget", F_DROID + "com.forrestguice.suntimeswidget_136.apk"),
    ("suntimes-1005", "forrestguice/SuntimesWidget", F_DROID + "com.forrestguice.suntimeswidget_136.apk"),
    ("androbd-381", "fr3ts0n/AndrOBD", F_DROID + "com.fr3ts0n.ecu.gui.androbd_20710.apk"),
    ("sweetlime-60", "plateaukao/sweetlime", "v7.6.0/app-release.apk"),
    ("justgoup-113", "ymarneth/JustGoUp", "0.1.53/justgoup-release-0.1.53.apk"),
    ("audiobookshelf-2184", "advplyr/audiobookshelf-app", "v0.14.2-beta/app-release.apk"),
    ("astracrypt-97", "gromif/AstraCrypt", "v2.4.0/astracrypt-2.4.0.apk"),
    ("android-luks-6", "full-disclosure/android-luks", "v.1.1/android_luks_v1.1.apk"),
]
START_FILES = {"episteme-664": {"/sdcard/Download/notes.md": "bugs/files/notes.md"}}


def main() -> None:
    bugs = []
    for bug_id, project, file in NEWER:
        report = f"{GITHUB}{project}/issues/{bug_id.split('-')[-1]}"
        address = file if file.startswith(F_DROID) else f"{GITHUB}{project}/releases/download/{file}"
        bug = {"id": bug_id, "app": bug_id.rpartition("-")[0], "report": report, "set": "newer", "android": 33}
        bug["report_sha256"] = report_sha256(download_report(report))
        bug |= {"app_file": address, "app_sha256": hashlib.sha256(download(address)).hexdigest()}
        if files := START_FILES.get(bug_id):
            bug["files"] = {
                place: {"from": path, "sha256": hashlib.sha256(download(path)).hexdigest()}
                for place, path in files.items()
            }
        bugs.append(bug)
    save(bugs)


if __name__ == "__main__":
    main()
