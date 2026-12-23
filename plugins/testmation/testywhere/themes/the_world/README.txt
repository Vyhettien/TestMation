THE WORLD THEME (the_world) - how to use it in the TestMation plugin

One theme with three pixel-art worlds, each a complete theme of its own in subthemes/:
- overworld  Overworld: grass block and deepslate (the first one, used when nothing else is chosen)
- the_end    The End: End stone and the purple void
- the_nether The Nether: quartz, blackstone and soul fire

To use it: give the theme "the_world" (the Overworld) or "the_world/the_end",
"the_world/the_nether" when you ask the agent to build a Testywhere page (command: testywhere build
--theme the_world/the_end). The page holds all three worlds: the student picks one in the
"Gói giao diện" window, and the page remembers that choice.

Each world has its own README.txt. The order of the worlds is the "subthemes" list of theme.json.

To customize a world: copy its folder (subthemes/the_end, for example) elsewhere, edit the files,
check it with theme check <folder> and install it with theme install <folder>.
Full guide: testywhere/docs/themes.md in the plugin folder.
