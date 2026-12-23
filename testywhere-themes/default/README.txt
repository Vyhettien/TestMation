Default: the built-in theme of the Testywhere page, with two sub-themes.

  testmation  TestMation: the page's own blue look from Template-To-Test (the first, used by default)
  leaf        Leaf: teal on warm paper

To use it: give the theme "default" (TestMation) or "default/leaf" when you ask the agent to build a
Testywhere page (command: testywhere build --theme default/leaf), or set testywhere.theme. The page
holds both: the student picks one in the "Gói giao diện" window.

To customize: theme new <name> makes a copy of Leaf with every interface text; check a theme with
theme check <folder>. Full guide: testywhere/docs/themes.md in the plugin folder.
subthemes/testmation/strings.json lists every interface text of the page.
