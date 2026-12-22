# The Pleroma Archive

A neutral repository of Gnostic records: <https://tribbles69.github.io/pleroma-archive/>.
A companion project to [The Church of Barbelo](https://tribbles69.github.io/Church-of-barbelo-/), kept
editorially independent of the Church's teaching.

**To add a text, see [texts/README.md](texts/README.md).** Drop a file into a folder and the site updates itself.

| Folder | What's in it |
|---|---|
| `texts/` | The Archive itself. Each folder is a section and each file a text |
| `site/` | The words and look of the pages. Edit the home page in `home.html` |
| `tools/submission-form/` | The script behind the submission form, and how to set it up |
| `tools/` | The builder. `build.py` turns the two folders above into the site, and `test_build.py` checks it |

To build it on a computer: `pip install -r tools/requirements.txt`, then `python3 tools/build.py`. The site is
written to `_site/`, which isn't kept in the repository. Pushing to `main` publishes it through GitHub Actions
(Settings → Pages → Source has to be **GitHub Actions**).

`catalogue.json` on the site lists every published text with its details, for anyone who wants to reuse it.

The policies are `privacy.html`, `terms.html`, `submission-terms.html` and `accessibility.html` in `site/`. They describe
how things are now, so change them, and the date at the top, before anything they describe changes. `404.html` is the
missing-page screen. When the Archive has its own domain, change `URL` near the top of `tools/build.py`.

Contact: pleromaarchive@gmail.com
