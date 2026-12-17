<p align="center"><img src="docs/logo.png" width="96" alt="Wilma Backup icon"></p>
<h1 align="center">Wilma Backup</h1>
<p align="center">Automatic, timed backups for your Blender projects.<br>
by <a href="https://wilmastudio.co">Wilma Studio</a></p>

## Features

- Starts on its own a few seconds after Blender or a project opens
- Choose the interval (minutes) and how many backups to keep
- Save backups to any folder, or in a `Backup` folder next to each project
- Extra backup on every Save, optional compression
- Settings live in **Preferences → Save & Load**

## Requirements

Blender 4.2 or newer.

## Install

1. Download `wilma_backup.zip` from the **Releases** page (not “Download ZIP” of the source).
2. In Blender: **Edit → Preferences → Add-ons → ▾ → Install from Disk**.
3. Pick the zip and make sure **Wilma Backup** is enabled.

Upgrading: uninstall the old version and restart Blender first.

## Usage

Open **Edit → Preferences → Save & Load → Wilma Backup**.

| Setting | Default |
|---|---|
| Minutes | 5 |
| Keep (per project) | 5 |
| Folder | `Documents/Blender Backups` |
| Save next to the project | off |
| Backup on every Save | on |
| Compress | on |

Backups are named `ProjectName_YYYY-MM-DD_HH-MM-SS.blend`. Only the oldest backups with this pattern for the same project are removed. Your working file is not replaced by a timed backup.

- After the first backup on open, timed backups are made only when something changed.
- A never-saved file is backed up as `Untitled` in the chosen folder.
- To continue from a backup, open it and use **Save As** over your project.

## فارسی

پلاگین بک‌آپ خودکار پروژه‌های بلندر. فایل `wilma_backup.zip` را از بخش Releases دانلود و با `Install from Disk` نصب کنید. تنظیمات در `Preferences > Save & Load` قرار دارد.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).

© 2026 Wilma Studio · https://wilmastudio.co
