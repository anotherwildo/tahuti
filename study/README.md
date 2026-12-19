# Tahuti Study (private edition)

Tahuti Study is a web edition of Tahuti for your own computer. Your whole
library is built into a Docker image, along with your deck pictures and the
Thelemic Day app, and you use it in a browser. Nothing has to be imported,
and it doesn't need any folders on your computer once it's built.

The public Tahuti on GitHub and the website stays as it is: people import
their own books and card pictures, and the symbolic faces are the
placeholders.

**Keep the image to yourself.** It contains your books and the deck's
paintings. Don't push it to Docker Hub or any other registry.

## What's in it

- **Today:** the Thelemic date, and four cards for the day: the Atu of the
  day's planet, the Atu of the Sun's sign, the small card of the Sun's decan
  and the Atu of the Moon's sign. Beside them is the full **Thelemic Day**
  app, with the dial, the four adorations, the lunar times, calendar
  reminders and the Liber 536 astrology.
- **Reading:** the same spreads and elemental dignities as Tahuti, drawn
  with your deck's pictures. Readings save to the journal.
- **Cards:** each card's correspondences and meaning, and where Crowley
  writes about it, from the card-by-card source map. That covers *The Book
  of Thoth*, Liber 777 and *777 Revised*, *The Vision and the Voice*, Liber
  AL with Crowley's comments, the Holy Books and their commentaries. Each
  reference opens the book at that page. Below that are the passages in your
  library that name the card.
- **Library:** every file in your Esoteric folder, by folder, with full-text
  search: `"phrase"`, `OR`, `word*`. You can read the extracted text page
  by page or open the original. PDFs open at the right page.
- **Liber AL:** any verse, the cards tied to it, and the passages in your
  library that quote or cite it.
- **Journal:** kept in the `tahuti-study-data` volume, so rebuilding never
  loses it. It's the same format as the desktop app's journal, so you can
  copy `~/.local/share/tahuti/journal.json` across.

## Build and run

You need Docker Engine with the buildx plugin (`sudo dnf install
docker-buildx-plugin`). Plug in the Elements drive, then:

```bash
study/build-private.sh
```

That uses `/mnt/Elements_2/eBooks/Esoteric` (or `/run/media/wildo/Elements/eBooks/Esoteric`) as the library and
`~/Downloads/Thoth Tarot Deck Remastered` as the deck. To use other folders,
pass them in order:

```bash
study/build-private.sh /path/to/library /path/to/deck
```

The script builds the `tahuti-study:private` image and starts it. Open
<http://localhost:9393>. The container restarts with Docker, and it only
listens on this computer, not your network. Set `PORT` to use another port.

### How long the build takes

- **First build:** reads and indexes every book. With about 20 GB of books,
  expect a long first build, mostly spent in PDFs.
- **PDFs with a nonsense text layer:** for example your *Book of Thoth*
  scan, whose pages are sideways. These are OCR'd again with the pages
  turned upright, which takes a few minutes each.
- **Scans with no text at all:** listed but not searchable. To OCR those
  too, run `OCR_MODE=scanned study/build-private.sh`; this can take hours.
- **Later builds:** reuse the index, so code changes rebuild in seconds.
  Adding, removing or changing any book rebuilds the whole index.
- **Updating Thelemic Day:** run
  `DAY_VERSION=2 study/build-private.sh` to fetch the newest version.

### Copying the journal from the desktop app

```bash
docker cp ~/.local/share/tahuti/journal.json tahuti-study:/data/tahuti/journal.json
```

### Interpretations with Ollama

If Ollama is running on this computer, a finished reading shows **Interpret
with Ollama**. The interpretation draws on the pages the source map gives for
each card and the best matches in the Thelema & Crowley folder, and cites
them; each citation opens the page. Saving the reading keeps it in the notes.

The container uses the host's network so it can reach Ollama at
`127.0.0.1:11434`, and listens only on `127.0.0.1:$PORT`, so it's still
private to this computer. Set `OLLAMA_URL` for another server.

## Files

- `Dockerfile`: your library, deck pictures and Thelemic Day come in as
  build contexts. The repository never holds them.
- `app/indexer.py`: pulls out each file's text and builds the SQLite FTS5
  index. Scans are OCR'd as described above.
- `app/server.py`: the FastAPI server.
- `app/static/`: the web interface.
- `sourcemap/tahuti-sources.json`: the card-by-card map into your editions,
  with page numbers in your PDFs. It holds locations only, no text from the
  books.
