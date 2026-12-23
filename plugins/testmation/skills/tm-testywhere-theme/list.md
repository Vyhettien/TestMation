# tm-testywhere-theme: list the themes

Read this when the user asks which themes there are, or how to use a sub-theme.

Run `theme list`. It prints the built-in themes (folders in the plugin's `themes/`: `default`
and `the_world`, which has the sub-themes `overworld`, `the_end` and `the_nether`), then the installed themes (`.zip` files in `~/.testmation/themes/`), each with its
name, the name people see and whether it has a dark scheme; a theme with sub-themes lists each
one below it. The theme chosen in the setting `testywhere.theme` is marked as selected. To use a
sub-theme, give `<theme>/<sub-theme>`: `testywhere build --theme the_world/the_end`, or the setting
`testywhere.theme` set to `the_world/the_end`. For a theme marked refused, run `theme check <name>` and
tell the user the reasons it gives; a line that says a file is not used explains why, so pass
that on to the user.
