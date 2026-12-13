---
name: read-academic-pdf
description: Read a local academic paper PDF, locate evidence by page, and inspect figures, tables, or equations visually before answering questions about them.
---

# Read an academic PDF

Use Bash with Poppler’s `pdftotext` and `pdftoppm`. To inspect a rendered page, use an image-capable tool such as `read`, `Read`, or `view_image`. Work on the supplied PDF without modifying it; keep extracts and images in a temporary directory.

## Read and locate

Set `pdf` to the paper’s absolute path. Verify the title and authors on the first page: a project may also contain templates, supplements, or replication reports.

```bash
pdf='/absolute/path/to/paper.pdf'
work=$(mktemp -d)
pdftotext -layout "$pdf" "$work/paper.txt"
printf 'Extract: %s\n' "$work/paper.txt"
```

Read the extract or search it for terms relevant to the question. `-layout` approximates spacing; if columns interleave, render the page instead. For a summary, check the main result against the methods and limitations, not just the abstract. For a narrow question, inspect the relevant passage and its surrounding context.

To locate candidate captions, the following optional search prints **1-based PDF page indices**, using the form-feed page breaks from `pdftotext`:

```bash
awk 'BEGIN { RS="\f" } { n=split($0,line,"\n"); for(i=1;i<=n;i++) if(line[i] ~ /^[[:space:]]*(Fig[.]?|Figure|Tab[.]?|Table)[[:space:]]+[[:alnum:]]/) print NR ": " line[i] }' "$work/paper.txt"
```

Inspect an actual caption to learn the paper’s convention. Search results are candidates, not counts: exclude in-text references and lists of figures, check appendices and supplementary numbering, and count a multi-panel figure once unless asked for panels. If a search returns nothing, check other spellings, capitalization, and page images before reporting zero.

## Inspect the page

```bash
page=1  # replace with the target PDF page index, not the printed page label
pdftoppm -f "$page" -l "$page" -singlefile -r 150 -png "$pdf" "$work/page-$page"
printf 'Image: %s/page-%s.png\n' "$work" "$page"
```

Open the resulting PNG with the image tool. Check axes, units, legends, and panel labels for plots; headers, units, and footnotes for tables; and signs, indices, and fractions for equations. Increase the resolution if labels are too small. If Bash calls use fresh shells, reuse the actual paths printed above rather than relying on variables from an earlier call.

If text extraction is empty or garbled, inspect a rendered page; a scan can be read visually or with OCR if available. Verify OCR-derived numbers against the image. If you cannot view the page, distinguish what the caption says from what you could not verify visually.

Cite the page and figure, table, or equation number with the answer. If printed and PDF page numbers differ, label which one you mean. Distinguish exact reported values from estimates read off a plot.
