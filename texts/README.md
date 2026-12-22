# Adding a text

1. Open the right folder in `texts/`: `sourced/` for ancient and scholarly works, `submitted/` for
   community writing, then the section.
2. Choose **Add file → Upload files**, drop the file in, and commit.
3. The site updates itself in a couple of minutes.

**This repository is public.** Only upload a submission once you've approved it and the writer has sent the agreement
line from the [submission terms](https://tribbles69.github.io/pleroma-archive/submission-terms.html). Keep that email.
If they chose a pseudonym, check that their real name isn't in the file, its name, or a Word document's properties.

## What goes at the top of the file

Start the file with its details, then a blank line, then the text.

A sourced text:

```
Title: The Hymn of the Robe of Glory
Translator: G.R.S. Mead (1908)
Source: Echoes from the Gnosis, vol. X, 1908
Rights: Public domain
Date: Syriac, c. 3rd century CE
About: The hymn also known as the Hymn of the Pearl.

The text starts here.
```

A submission:

```
Title: Title of the work
Author: The name or pseudonym they asked for
Rights: By permission of the author

The text starts here.
```

| Detail | Needed? | Notes |
|---|---|---|
| Title | Always | |
| Rights | Always | Has to start with `Public domain`, `CC0`, `CC BY`, `CC BY-SA`, `Original` or `By permission` |
| Source | Sourced texts | The edition or site it came from |
| Translator | Public domain texts | With the year it was published. Write `none` for a text in its original language |
| Author | Submissions | |
| Date, Language, Codex, Tradition, About, Added | No | Shown if you give them |
| Order | No | A number, to place it within its section. Otherwise A to Z |
| Layout | No | `verse` or `prose`, if line breaks come out wrong |
| Status | No | `coming` lists it as "Coming soon". Only the title is needed |

## Files you can use

- **`.txt`, `.md`, `.docx`:** details at the top, as above. In Word, each detail goes on its own line.
- **`.pdf`:** shown as a download, not on the page. Put the details in a second file beside it: for
  `My Gospel.pdf`, that's `My Gospel.info.txt`.
- An `.info.txt` file works for the other types too, so you can leave a contributor's file exactly as they sent it.

The file's name becomes its web address, so `Gospel of Thomas.txt` is at `/texts/gospel-of-thomas/`.
Renaming the file breaks links to it.

## If a text doesn't appear

GitHub emails you that a run failed. Open it and the summary names the file and what it needs. Until that's
fixed, the text stays off the site, and everything else is published as normal.

## New sections

Make a new folder inside `sourced/` or `submitted/` with a text in it, and it becomes a section. To set its
description, add a file called `_section.txt`:

```
Title: Sethian Texts
About: One line describing the section.
Order: 15
```

A folder inside a section becomes a heading within it. A sourced section with no texts in it, such as Hermetica,
stays off the site until it has one.
