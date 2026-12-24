[🇧🇷 Português](README.md) · 🇺🇸 English

# Pomar Notes

The macOS Notes app: folders, checklists, tables, images and Quick Note, all stored on your own computer.

Part of **[Pomar OS](https://github.com/Pomar-OS/pomar-os)**, which brings the Mac way of working to any computer running Ubuntu 24.04, especially old Macs. Development happens in `pomar-os`; this repository is a copy synced on every release, for anyone who wants to study or reuse just this program. The interface is in Brazilian Portuguese (in Pomar OS this app is called **Notas**).

![Notes](https://raw.githubusercontent.com/Pomar-OS/pomar-os/main/docs/imagens/notas.webp)

## What it does

- Folders, a list with thumbnails and the editor; view as List (⌘1) or Gallery (⌘2)
- Title, Heading, Subheading, Body and Monospaced styles; bulleted, dashed and numbered lists
- Checklists (⇧⌘L) with "Move Checked Items to Bottom", tables (⌥⌘T), images, links and the Sequoia highlight colours
- Pin notes, sort by date or title and search in the note (⌘F) or in all notes (⌥⌘F)
- Export as PDF, text or Markdown; import .txt, .md and .html; print
- Recently Deleted for 30 days and Quick Note, a small window that stays on top

## Shortcuts

| Shortcut | What it does |
|---|---|
| ⌘N | new note |
| ⇧⌘N | new folder |
| ⇧⌘T / ⇧⌘H / ⇧⌘J / ⇧⌘B | title / heading / subheading / body |
| ⇧⌘M | monospaced |
| ⇧⌘7 / ⇧⌘8 / ⇧⌘9 | lists |
| ⇧⌘L / ⇧⌘U | checklist / check item |
| ⌥⌘T | table |
| ⌘K | link |
| ⌘F / ⌥⌘F | find in note / in all notes |
| ⌘1 / ⌘2 | list / gallery |
| ⌘P | print |

## Use

The easiest way is to install the whole of Pomar OS: see the [install guide](https://github.com/Pomar-OS/pomar-os/blob/main/docs/INSTALL.en.md).

To study or run just this program on Ubuntu 24.04 with KDE Plasma 5, the code is in `src/` (with `src/comum/`, the library shared by the apps). Dependencies for each app are listed in step `75-macos.sh` of pomar-os.

The names shown on screen come from the brand package (`src/comum/marca.py`).

## Tests

The `teste_*.py` files run headless (`QT_QPA_PLATFORM=offscreen`) with fake data and services.

## License and authors

GPL-3.0. Created by **Alan Grossi** and **Claude** (Anthropic), 2026.

