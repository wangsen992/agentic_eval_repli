# Acceptance Modes

Use `acceptance_mode` in `spec/reproduction_matrix.csv` to tell the harness what kind of match a target requires.

## Modes

- `exact-visual`: use when the figure itself is the claim and close visual agreement matters. Expect visual metrics such as `ssim`, `pixel_diff`, or `mean_abs_diff`, plus reference/candidate paths.
- `numeric-equivalence`: use when the scientific claim is a value, limit, ranking, or quantitative summary. The curve shape may differ if the underlying result matches within tolerance.
- `distributional-equivalence`: use when the claim is about a posterior, empirical distribution, uncertainty band, or sampling behavior. Require non-visual metrics that describe the distributional match.
- `qualitative-structural`: use when the claim is about regime changes, phase portrait structure, stability, ordering, or another non-pixel structural property. A clear comparison note is mandatory; numeric support is optional but helpful.

## Practical guidance

- Use `exact-visual` sparingly. It is the wrong default for stochastic trajectories, convergence curves, and any plot whose exact shape depends on seeds, smoothing, burn-in, or plotting defaults.
- For convergence plots, prefer `numeric-equivalence` with metrics such as final-value error, relative error, settling time, or asymptotic gap.
- If the paper’s figure is mainly illustrative and the claim lives in the numbers, the acceptance mode should reflect the numbers, not the drawing.

## Validation behavior

- `exact-visual` requires at least one visual comparison metric and explicit reference/candidate paths in comparison evidence.
- `numeric-equivalence` rejects visual-only evidence such as SSIM without a non-visual metric.
- `distributional-equivalence` rejects visual-only evidence and expects non-visual distributional metrics.
- `qualitative-structural` relies on a substantive comparison note and optional supporting metrics.
