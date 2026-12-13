Read and follow `skills/paper-replication/SKILL.md` and resume the case at
/workspace/work/workspace/case_study from the existing harness state.  Run
`status`, follow `next_action`, and continue the actual replication work.  Do
not stop merely because validate-spec, validate-progress, or validate-report
passes. Continue until every target in spec/reproduction_matrix.csv is
genuinely reproduced using the acceptance_mode appropriate to the paper's
claim, baseline targets use the actual paper method rather than an artifact
generator or pattern-matching stand-in, and validate-completion passes.  Use
local compute only. If blocked, record the blocker; do not claim a match.
