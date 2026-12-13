# Working on the project skills

Use Vim-style hard wrapping for Markdown prose: `textwidth=80`. Insert real
line breaks rather than relying on display wrapping. Format each paragraph or
list item separately with `gq`; preserve headings, blank lines, and list
markers. Leave YAML front matter, code blocks, and long links intact when a
line break would change their meaning. Reflow only the text you edit.

Keep skill instructions focused on what the agent should do. For
`paper-replication-text-prompt-only`, use `paper-replication-hans-adapt` as the
source of truth. Describe its workflow and checks in prose without requiring
its scripts or implying that an automated check ran. Keep reviewer commentary
and cross-run evaluation procedures out of the skill.
