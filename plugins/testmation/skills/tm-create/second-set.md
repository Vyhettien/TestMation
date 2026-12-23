# The second set of an existing exam

Read this file when you convert an existing exam again for its second platform (section
6 of `SKILL.md`, step 5).

A value of `extra_platforms` that this prompt did not set adds no second set to an
existing exam. A second set that exists keeps the options it was made with, unless this
prompt changes them: the settings of today do not decide. Read them from that set's `.md`
and pass them to `convert` as `--numbering`, `--groups` and `--azota-style`: numbering
`per_part` when the question numbers start again at each part, else `continuous`; groups
`on` when the file groups questions outside the English parts, marked the way the template
of that set's platform marks a group (read its group section: the mark is not always a
heading), else `off`; the English parts do not count, since every set keeps them whatever
`groups` is; for an Azota set, answer style `1` when the right answers sit on an answer
line of the solution, `2` when a mark stands before the label of the right option.
