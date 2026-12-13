---
name: paper-replication
description: Replicate computational results from a supplied paper PDF, one target at a time. Record the method, producing run, comparison, and report location for each result.
---

# Paper replication

## Prepare or resume the case

For a new case, copy the supplied PDF to `paper/task_paper.pdf` without changing
the original. Extract layout-preserving text once to `paper/task_paper.txt`.
Record both SHA-256 hashes. In `paper_manifest.json`, identify the source,
permitted inputs, compute resources, and command for reproducing the results.
Choose the implementation stack from the paper; do not use author code unless
explicitly permitted.

On resume, verify both hashes and stop on mismatch. Read
`spec/reproduction_matrix.csv` and `todo.md` for the active target, failed
checks, and next action. Use the workspace, not chat history, as the record.

## Inventory the paper and define the tests

Inspect every PDF page, including appendices. List each figure and table by its
caption label and 1-based PDF page; index continuations separately. Note cited
data sources. Keep reference crops under `artifacts/paper_figures/`. Reuse a
crop only if its recorded PDF and crop hashes match and inspection confirms the
complete item: caption, panels, axes and legends, or table headers, rows and
footnotes. Extract missing or invalid crops, inspect them against the page, and
record their paths, hashes, and unresolved gaps in `spec/paper_figure_notes.md`.

In `spec/`, describe the targets, equations, implementation plan, and unresolved
assumptions. Cite paper-backed decisions by PDF page and 1-based line range in
the extracted text. Distinguish the paper’s requirements from assumptions or
tolerances you choose.

List every target figure, table, or experiment in
`spec/reproduction_matrix.csv`. Give each row a stable ID, paper reference,
claim, expected artifact path, report anchor, status, and acceptance rule.
Choose the rule before judging the output:

- **Numeric equivalence:** compare the claimed value or summary using a
nonvisual metric and stated tolerance.
- **Distributional equivalence:** compare the claimed distributional property,
such as quantiles or coverage, with a nonvisual metric; do not require identical
draws.
- **Qualitative or structural agreement:** state which relationship, ordering,
or regime must agree and describe the observed agreement or discrepancy.
- **Exact visual agreement:** use only when appearance is the claim. Record
reference and candidate paths and a measured visual difference or similarity.
For a convergence plot, test the claimed convergence quantity instead if that is
what matters.

Before starting target work, check that the inventory covers the paper, the
matrix is nonempty, and the specifications contain no unfilled placeholders.

## Reproduce one target at a time

1. Select one `PLANNED` row. Mark it `ACTIVE` in the matrix and name the same
   target in `todo.md`, with its open questions, remaining checks, and next
   action.
2. Implement the paper’s method and run it. For each attempt, save a run ID,
   command, working directory, exit status, logs, and hashes of produced
   artifacts. Keep failed runs. Write generated figures and tables under
   `artifacts/figures/` and `artifacts/tables/`, never among the paper
   references.
3. Link the candidate and its hash to the successful run that produced it.
   Record the project code, configuration, inputs, seed, method components, and
   paper passages or equations they implement. A copied output, traced curve, or
   program that merely imitates a paper figure is not a baseline replication.
   Label alternate methods separately.
4. Compare the generated result with the reference using the row’s rule. Save
   both paths, the measured metrics or structural findings, and the verdict.
   Embed each reproduced figure or table in `report/main.tex` at its declared
   anchor.
5. Mark the row `MATCHED` only after checking the artifact, successful run,
   method provenance, comparison, and report entry. Record any failed check and
   the next action in `todo.md`. Retry a miss within the available resources; if
   blocked, record why instead of claiming a match. Keep the matrix and ledger
   consistent. On interruption, preserve the active target; on acceptance,
   advance to the next planned row.

## Check completion

Compile `report/main.tex` to `report/main.pdf`. Reconcile the matrix with the
paper inventory and check every matched row against its evidence. Finish only
when every target is `MATCHED`, no target is active in either the matrix or
`todo.md`, every matched figure or table appears at its report anchor, and the
PDF exists. Otherwise list the remaining target IDs and failed checks. Report
these as manual checks, not an executable validator’s verdict.
