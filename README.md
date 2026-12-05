# Tahuti

A **Thoth tarot** companion for Linux, built with Qt for Fedora with KDE
Plasma. It gives readings, shows the full correspondences of every card, and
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
- **Card faces:** drawn from each card's colours, Hebrew letter and signs.
  The published deck's paintings are under copyright, so the app doesn't
  use them.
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

![Tree of Life spread](docs/screenshot-tree.png)

## Your books stay yours

The app ships no text from Crowley's books. The books you import are
converted to plain text and kept only on your computer, in
`~/.local/share/tahuti/library`. Nothing is uploaded or shared.

## Install (Fedora)

```bash
./install.sh
```

The script installs PySide6, pypdf and a Hebrew font with `dnf`, then adds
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
- `tahuti/gui.py`: the interface

## License

MIT for the code and the app's own card texts. Crowley's works are not
included.
