# tm-testywhere: change a page that already exists

Read this when the user wants another look or a newer exam on a page made before, or has only
the page left.

- Another look: make the page again from the same `.md` with another `--theme` (`SKILL.md`, section 4).
- The exam changed: make the page again from the changed `.md`. If the exam's Word file was
  edited, exit code 7 of `troubleshooting.md` applies first.
- Only the page is left (the `.md` is lost):
  `python "<plugin folder>/tm.py" testywhere export "<page>.html"` writes the exam back as a
  `.md` (OLM syntax) with its images, next to the page or where `--out` says. Then make the
  page again from that `.md`.
