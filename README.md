# Tahuti

A **Thoth tarot** companion for Linux, macOS and Windows, built with Qt. It gives readings, shows the full correspondences of every card, and
searches **your own copies** of Aleister Crowley's books for the passages
about each card.

![A reading](docs/screenshot-reading.png)

## Features

- **All 78 cards with their Thoth titles and attributions:**
  - Atu IV The Emperor takes Tzaddi and Atu XVII The Star takes He
    (Liber AL I:57); Adjustment is VIII and Lust is XI.
  - The small cards are the Lords of each decan, such as *Strife*:
    Saturn in Leo.
  - Each court card shows the element of its element and the zodiac degrees
    it rules.
- **Correspondences:** Hebrew letter, path on the Tree of Life, Sephira,
  planet or sign, and King-scale colour, with the card's place lit on a Tree
  of Life diagram.
- **Card faces:** symbolic placeholders drawn from each card's colours,
  Hebrew letter and signs. The published deck's paintings are under
  copyright, so the app doesn't ship them. If you own pictures of a deck,
  choose **Deck › Use My Own Card Images** and pick their folder; see
  [Your own card pictures](#your-own-card-pictures).
- **Meanings** written for this app, following Crowley's interpretations.
- **Spreads:**
  - one card
  - three cards
  - five in a row
  - the Tree of Life
  - the Celtic Cross

  Cards are shuffled with your system's secure random source.
- **Elemental dignities** in place of reversed cards, as Crowley taught.
  Fire and Water oppose each other, and so do Air and Earth.
- **Your library:**
  - Import your PDF, EPUB, HTML or text copies of *The Book of Thoth*,
    *The Vision and the Voice*, *The Holy Books of Thelema*, Liber AL and
    the commentaries.
  - Every card then lists the passages that discuss it, with page numbers.
  - Search the whole library.
  - Look up any verse of **Liber AL**, such as `I:57`, together with every
    passage in your other books that cites it.
- **Journal:**
  - Each saved reading is stamped with the date and the **Thelemic date**,
    for example ☉ in 12° ♐ · ☽ in 27° ♎ · Dies Veneris · Anno Vxii.
  - Add notes to any reading, and export the whole journal to Markdown.
- **Thelemic date calculator** (**Tools › Thelemic Date Calculator**): the
  Thelemic date of any moment in any time zone, such as a birthday or the
  date of a ritual. The day of the week follows the time zone you choose, and
  dates before the spring equinox of 1904 are shown without an Anno.
- **Astrological charts** (**Tools › Astrological Chart**): the planets, lunar
  nodes and aspects at any moment from 1800 to 2100. Add a latitude and
  longitude for the Ascendant, Midheaven and houses (Placidus, Equal or Whole
  sign). Every position lists its Thoth cards: the Atu of the planet and sign,
  and the small card of the decan. Positions come from
  [Astronomy Engine](https://github.com/cosinekitty/astronomy) (MIT), accurate
  to about one minute of arc, and need no download or internet connection.

![Tree of Life spread](docs/screenshot-tree.png)

## Interpretations with a local AI (optional)

If [Ollama](https://ollama.com) is running on your computer, the Reading tab
gets an **Interpret** button. It finds passages that name each card in your
imported books, gives them to your local model with the cards, positions and
dignities, and writes a reading that cites those passages as [1], [2] and so
on. Click a citation to open the passage. **Save to journal** keeps the
interpretation and its sources in the reading's notes.

Everything stays on your computer. Without Ollama the button simply doesn't
appear. On a Mac or Windows PC, install it from [ollama.com](https://ollama.com) and run
`ollama pull qwen3:8b`. On Linux:

```bash
sudo dnf install ollama          # or see ollama.com
sudo systemctl enable --now ollama
ollama pull qwen3:8b             # or qwen3:4b on smaller graphics cards
```

`OLLAMA_URL` points Tahuti at another Ollama server, and `TAHUTI_MODEL` picks
the default model; you can also choose the model in the interpretation window.

## Your books stay yours

The app ships no text from Crowley's books. The books you import are
converted to plain text and kept only on your computer, in
`~/.local/share/tahuti/library` (on a Mac, `~/Library/Application Support/tahuti/library`;
on Windows, `%APPDATA%\tahuti\library`). Nothing is uploaded or shared.

## Your own card pictures

Tahuti never ships deck artwork. If you have scans or photos of a deck,
choose **Deck › Use My Own Card Images** and pick the folder. Tahuti matches
the files by name and shows them in place of the symbolic faces. Cards it
can't match keep their symbolic face, and **Deck › Use Symbolic Faces**
switches back.

Names are matched loosely. These all work:
`00 Fool.jpg`, `11---Lust.jpg`, `Atu-XIV-Art.png`, `Cups-03.jpg`,
`Three of Swords.png`, `Queen of Disks.png`, `Coins 10.jpg` and
`card-back.jpg`. The pictures stay where they are; Tahuti only remembers the
folder, in `deck.json` next to your library.

## Tahuti Study

[`study/`](study/README.md) holds a private web edition for a single
computer. It builds a Docker image with your own library, card pictures and
the Thelemic Day app inside, and you use it in a browser. Nothing in this
repository contains any book text or deck artwork; those only go into the
image you build on your own machine.

## Install on macOS or Windows

Download it from the [latest release](https://github.com/anotherwildo/tahuti/releases)
that has a Mac or Windows file:

- **Mac:** `Tahuti-…-macOS-Apple-Silicon.dmg` (M1 or later) or
  `Tahuti-…-macOS-Intel.dmg`. Open it and drag Tahuti to Applications.
- **Windows 10 or 11:** run `Tahuti-…-Windows-Setup.exe`.

Until the downloads are signed, your system warns you the first time:

- **Mac:** open Tahuti once, then go to **System Settings > Privacy & Security**
  and click **Open Anyway**.
- **Windows:** click **More info**, then **Run anyway**.

## Install from the download (Fedora, Debian/Ubuntu or Arch)

```bash
./install.sh
```

The script installs PySide6, pypdf and a Hebrew font with your package manager (dnf, apt or pacman), then adds
**Tahuti** to your applications menu. To remove it, run `./uninstall.sh`.
Your library and journal are kept.

To run it from the source folder without installing:

```bash
sudo dnf install python3-pyside6 python3-pypdf
python3 -m tahuti
```

## Development

```bash
pip install pytest && python3 -m pytest
```

- `tahuti/cards.py`: the deck, correspondences, meanings and dignities
- `tahuti/library.py`: importing, searching and Liber AL verses
- `tahuti/faces.py`: drawing the card faces
- `tahuti/thelemic.py`: the Thelemic date
- `tahuti/calculator.py`: the Thelemic date calculator window
- `tahuti/gui.py`: the interface

## License

MIT for the code and the app's own card texts. Crowley's works are not
included.

## Install on Debian, Ubuntu or Arch

**Debian 13 and Ubuntu 26.04:** add the apt repository once, then install as usual. Updates come with `sudo apt upgrade`.

```bash
sudo curl -fsSLo /etc/apt/keyrings/wildo-apps.gpg https://anotherwildo.github.io/Packages/wildo-apps.gpg
sudo curl -fsSLo /etc/apt/sources.list.d/wildo-apps.sources https://anotherwildo.github.io/Packages/wildo-apps.sources
sudo apt update
sudo apt install tahuti
```

**Arch Linux:** from the AUR, for example `yay -S tahuti`.

These packages are built from this repository's release tags by
[anotherwildo/packages](https://github.com/anotherwildo/Packages).

## Install from Copr (Fedora)

```bash
sudo dnf copr enable anotherwildo/apps
sudo dnf install tahuti
```

New versions then arrive with your normal `sudo dnf upgrade` (or in Discover). If you
installed Tahuti earlier with `install.sh`, run `./uninstall.sh` first so the old copy
doesn't shadow the packaged one.

## Publishing a release

1. Bump `version` in `pyproject.toml` and add an entry to `%changelog` in
   `packaging/tahuti.spec`.
2. Commit, then tag and push: `git tag vX.Y.Z && git push origin main vX.Y.Z`.
3. Publish a release for the tag on GitHub. The **macOS and Windows** workflow builds the
   Mac disk images and the Windows installer and attaches them.

The **Copr release** workflow checks the tag matches `pyproject.toml` and starts a build in
the `anotherwildo/apps` Copr project. The **RPM build** workflow test-builds and installs
the package on every push. It needs the repository secret `COPR_CONFIG` (your token from
<https://copr.fedorainfracloud.org/api/>) and the repository variable `COPR_PROJECT` set to
`anotherwildo/apps`.
