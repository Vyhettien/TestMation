# tm-animate: an animation from a sequence of images

Read this file when the frames are images that already exist (`SKILL.md`, section 3, way 2).

**A sequence of images** that already exist: images the user gave, or several `.png`
files made one by one with `figure` (for example `khung_1.tex` ... `khung_6.tex`).
Each image is one frame, in the order given; a pattern such as `"khung_*.png"` takes
them in the order of their numbers (2 before 10).

From a sequence of images:

```
python "<plugin folder>/tm.py" animate "<folder>/khung_*.png" --out "<folder>/<name>.gif"
```

Without `--out` the animation goes next to the first image, named after it.

Then go on with `SKILL.md`, section 5, from step 3: the format, the paths the command
prints and the size of the `.gif` hold for a sequence of images too.
