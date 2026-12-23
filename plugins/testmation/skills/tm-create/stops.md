# The stops of a new exam

Read this file before you start a new exam (section 3 of `SKILL.md`). An unfinished run
and an existing exam never come here: they take the template and the platform from the
exam's own files.

Before you start a new exam there are four places where you may stop and ask the user.
There are no others. Once the last of them is passed, the run has started, and from
then on you never ask (`SKILL.md`, section 11).

To see where you stand, run `template list`. It prints the loaded templates and marks
the one in use. The template in use is the value of the setting `platform`: the name
of a loaded template, or empty until the user chooses one. Every template is made for
one platform; its platform code (`olm` or `azota`) is the `platform` value in its
`template.json`. `template list` prints each template's platform code; if this version
does not, run `template show <name>`: it prints the template's folder; read `platform`
in its `template.json`.

Testywhere has no syntax and no template of its own yet: a Testywhere exam is written
in the OLM syntax, and what it makes is a Testywhere page instead of a `.docx`. So for
stops 2 and 3 a main platform Testywhere counts as `olm`: it needs a loaded OLM template.
Testywhere is the main platform only when it is the only platform the prompt names. When
the prompt names it together with OLM or Azota, in any order, that other platform is the
main set, made as usual with its `.docx`, and `testywhere` goes to `extra_platforms`
(`SKILL.md`, section 4, item 4).

Only the main platform goes through stops 2 and 3: the platform the prompt names first,
or the only one it names. A second platform in the prompt goes to `extra_platforms`
(`SKILL.md`, section 4, item 4); it needs no template and never causes a stop.

### Stop 1: TestMation is not set up

A command ends with exit code 3, or there is no usable Python (`SKILL.md`, section 1). Follow
`tm-setup`; it asks the user before it installs anything. Then continue here.

### Stop 2: no template to work with

- No template is loaded: `template list` shows none, and other commands end with
  exit code 4.
- Or the prompt names a main platform and no loaded template has its platform code,
  for example "tạo đề Azota" when only a template for OLM is loaded.

Stop. Tell the user which template is missing (or, when the prompt names no platform,
that no template is loaded) and that templates are loaded with the `tm-template`
skill. Ask, for example:
"Chưa nạp mẫu Azota. Tôi nạp mẫu này bằng tm-template nhé?"
If the user agrees, follow `tm-template`; if you cannot load that skill, read
`<plugin folder>/skills/tm-template/SKILL.md` and follow it. If this plugin has
neither, end the run and say so. Then run the checks of this section again. When the
user named the template to load, that answer is also the choice of stop 3: run
`config set platform <that template>` after it is loaded. If the user does not want
to load a template, end the run.

Never load or copy a template yourself.
Never make the exam with a template of another platform.
TestMation makes exams for OLM, Azota and Testywhere only; for any other platform say so
and end.

### Stop 3: no template is chosen

Check these cases first, in this order. The first one that fits decides, and none of
them asks:

- The prompt names a loaded template by its name: run `config set platform <name>`.
  A template name wins over a platform code spelled the same way.
- The prompt names a main platform and exactly one loaded template has its platform
  code: run `config set platform <that template>` and go on.
- The prompt names no platform and `platform` holds a loaded template that fits: use
  it.

Otherwise ask one question, in these three cases only:

- The setting `platform` is empty and the prompt names no platform (commands end with
  exit code 5). Ask even when only one template is loaded: the plugin never chooses
  for the user.
- The prompt names a main platform and two or more loaded templates have its platform
  code, even when `platform` already holds one of them.
- `platform` holds a template that is no longer loaded, or that no longer fits this
  plugin version (commands end with exit code 6). Say so first. The user may also load
  it again with `tm-template`.

The question is "Làm theo mẫu nào?", followed by the names that `template list` prints.
When the prompt names a platform, list only the templates with that platform code, the
one in `platform` first, for example: Làm theo mẫu nào: `olm_truong` (đang dùng) hay
`olm`. Write the answer with `config set platform <template name>`, then run to the end
without another question.

### Stop 4: a template that is not official is being loaded

This happens only inside `tm-template`, when stop 2 sent you there and the user gives a
template of their own. `tm-template` shows the user what the template holds and asks
before it loads it. This skill asks nothing more.

### When you cannot ask

In a no-question mode (the agent was started with `-p`, or runs with nobody to answer),
do not choose and do not wait. At any of the four stops, end the run and tell the user
what to do first or what to add to the prompt:

- Stop 1: set TestMation up first, in a session where you can answer (`tm-setup`).
- Stop 2: load the template first, for example with the prompt "nạp mẫu OLM".
- Stop 3: name the template in the prompt, for example "tạo đề theo mẫu olm từ file
  ..."; list the loaded templates in your reply.
- Stop 4: load that template in a session where you can answer.
