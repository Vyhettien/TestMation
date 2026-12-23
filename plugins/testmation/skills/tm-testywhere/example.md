# tm-testywhere: sample job

Read this for a worked run, from the user's words to the finished page.

The user writes "tạo trang làm bài từ file này" and attaches
`D:/Ôn tập/Toán 12 - Hàm số.md`, a `.md` made by the plugin, outside any exam folder:

1. Run the setup check of `SKILL.md`, section 1.
2. Run `python "<plugin folder>/tm.py" testywhere build "D:/Ôn tập/Toán 12 - Hàm số.md"`.
3. Exit code 0: the page is `D:/Ôn tập/Toán 12 - Hàm số.html`, with the theme of
   `testywhere.theme`. Tell the user what `SKILL.md`, section 9 lists.
4. Exit code 7 instead: run `sync` on the `.md`, then step 2 again.
