# Testing the Testywhere page in a browser

All browser tests for the Testywhere page drive a local headless Chromium browser the same way.

## Method

- **Browser**: a Chromium browser already on the machine, run headless. The helper
  `tests/testywhere_browser.py` tries `TESTMATION_TEST_BROWSER` when it is set, else Microsoft
  Edge, else Google Chrome, and keeps the first one that prints the DOM of a tiny probe page. When
  none works, the browser tests are skipped (the only allowed skip: a tool missing on the machine).
  On the development machine (2026-12-11) headless Edge 158 exits at once without output, so the
  tests run on Chrome.
- **No `playwright`**: the plugin adds no
  dependency for this. The browser's own `--dump-dom` is enough: the test appends a script to a
  copy of the page (`run_steps`). That script waits for the formula library
  (`<html data-math-ready="1">`), runs the steps of the test written in JavaScript (clicks with
  `element.click()`, reads of the DOM, `getComputedStyle`), and writes a JSON result into the
  page; the helper reads it from the dump. A small script put at the start of `<head>` records
  every script error from the moment the page starts, so an error while the page starts or while
  the steps run fails the test.
- **Offline**: every run uses a new profile, sends all requests to a proxy on a closed local port
  and makes every host name fail to resolve. The tests also list
  `performance.getEntriesByType('resource')`; a control test shows that a request to the network
  does appear there.
- **Screenshots**: `screenshot(page_html, target, width=375, height=...)` saves a PNG
  with `--screenshot` at the given window size. `tests/test_testywhere_math_fit.py` checks that
  formulas stay inside their frame this way: the page opens itself again in a frame of the width
  under test (375 or 1280 px) that covers the window, shows the whole exam, then draws formula
  ink black, the cards one light colour and everything else white; every pixel row of the
  screenshot must have its ink between the edges of a card. The picture alone is read, so it
  needs no measurement from another run of the browser. Two traps: the page eases its colours
  in (CSS transitions), so the ink stylesheet sets `transition:none`; and `--screenshot` takes
  the picture when the time budget ends, ready or not, so the outer page shows a mark beside
  the frame once the frame is done, and a picture without the mark is taken again with more
  time (`preview` of a page works the same way).
- Browser processes run in a Windows job object, so helper processes the browser leaves behind
  end with the test; output goes to files, never to pipes.

## Writing a test

```python
from testywhere_browser import run_steps
from testmation import testywhere_data

page = testywhere_data.fill_page(template_text, testywhere_data.exam_to_page_data(exam, title="Đề"))
seen = run_steps(page, """
  await click('#startBtn');
  return $$('#testBody .card.q').length;
""", tmp_path / "page")
```

Inside the steps: `$`, `$$`, `click(selectorOrElement)` (waits 60 ms after the click) and
`sleep(ms)` are available. Time in the page is virtual (`--virtual-time-budget`), so waits cost
almost nothing.

## Previewing the template while editing it

`testywhere.html` holds a sample exam, the OLM exam
`dev-tests/tests/fixtures/testywhere_preview/Testywhere_Preview.md` (50 questions of 11
subjects, 18 images), in the element `#tm-preview-data`. Opened as it is in a browser, the template
shows that exam with a notice on top, so a change to the page can be seen at once: edit, save,
reload. The template has no theme data, so the preview starts from the page's built-in look.
The raw text of that exam lies beside the template as `testywhere/testywhere_preview.md` (its
images are inside it): the same bytes, written by `dev.testywhere_preview` together with the sample.

To see a theme while making it, zip its folder and add the `.zip` in the page's **Gói giao diện**
window (top bar), as on any Testywhere page: it is applied at once and kept in the browser. After a
change to the theme, add the `.zip` again: a pack with the same name replaces the old one.

`testywhere build` (testywhere_data.fill_page) leaves the sample out of every page it makes. After a
change to the sample `.md`, to the page data or to the slots of the template, write the sample again
from `plugins/testmation`:

    PYTHONPATH=dev-tests uv run python -m dev.testywhere_preview
    PYTHONPATH=dev-tests uv run python -m dev.testywhere_preview --check

`tests/test_testywhere_preview.py` fails while the sample in the template is out of date.
