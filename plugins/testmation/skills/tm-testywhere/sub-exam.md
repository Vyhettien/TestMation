# tm-testywhere: the question counts of a sub-exam

Read this when the user gives question counts for a random sub-exam, before you make the page
(`SKILL.md`, section 6).

A sub-exam gives every attempt a new random set of questions, with a fixed number of questions
from each part. There are two ways to get one.

- **Counts fixed when the page is made.** When the user gives the counts (for example 12
  questions from part 1 and 4 from part 3), set them before making the page:

  ```
  python "<plugin folder>/tm.py" config set testywhere.subexam "{\"1\": 12, \"3\": 4}"
  ```

  `"1"` is the first part of the exam (the first `#` heading, in the order of the `.md`); a part
  the setting does not name keeps all its questions. Every attempt on the page then draws
  exactly these counts, never the same set twice in a row, and a question of a group always
  comes with the group's shared material. The setup screen shows the counts in the box
  "Đề con ngẫu nhiên"; students cannot change them. A count above the number of questions of its
  part, or for a part the exam does not have, stops the command (`troubleshooting.md`). The setting stays
  for every page made later: once the page is made, tell the user, and set it back with
  `python "<plugin folder>/tm.py" config set testywhere.subexam {}` unless they want the same
  counts for their next pages. To change the counts of a page, set them again and make the page
  again.
- **Counts chosen by each student.** With `testywhere.subexam` empty (`{}`, the default), the
  setup screen of the page has the box "Tạo đề con ngẫu nhiên": the student sets how many
  questions to draw from each part and presses "Rút và bắt đầu"; every draw gives another set.
