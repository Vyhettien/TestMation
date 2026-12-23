Put font files in this folder, with these exact names (extension .woff2, .woff, .ttf or .otf):

  body.*              main font of the whole page
  body_bold.*         bold weight of the main font (without it, the browser fakes bold)
  body_italic.*       italic of the main font
  body_bold_italic.*  bold italic
  heading.*           font of the exam title and headings
  mono.*              font of code

If body.* is a "variable" font (one file with every weight), set "fonts": { "variable": true } in theme.json.
Only use fonts you are allowed to share. A .txt file like this one does not affect the theme.
