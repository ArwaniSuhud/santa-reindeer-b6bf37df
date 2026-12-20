# santa-reindeer-b6bf37df

[![make.fun · u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df](https://make.fun/badge/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df.svg)](https://make.fun/bounty/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df?utm_source=github&utm_medium=readme&utm_campaign=u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df)
[![rank](https://make.fun/badge/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df/ArwaniSuhud/santa-reindeer-b6bf37df/rank.svg)](https://make.fun/bounty/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df)
[![reward](https://make.fun/badge/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df/ArwaniSuhud/santa-reindeer-b6bf37df/reward.svg)](https://make.fun/bounty/u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df?utm_source=github&utm_medium=readme&utm_campaign=u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df)

One wordless 1024×1024 image, drawn entirely in code: Santa's red-nosed
reindeer caught fast asleep in the snow on Christmas night — Santa hat
flopped over its forehead, tongue lolling, snore bubbles drifting up,
one hind leg twitching in a dream. The harness is only half on: the
chest strap still shines with gold bells while the belly strap spills
undone across the snow, bells scattered, buckle empty. Behind it the
sleigh waits under a full moon, lantern lit, gift sack overflowing,
tow rope sagging in a lazy coil — nobody is pulling anything tonight.
A half-eaten carrot and one slipped-off boot complete the scene.

Pure Python 3 standard library: a hand-written span-fill rasterizer
(polygons, rotated ellipses, Catmull-Rom ribbons, alpha blending via
byte translation tables) supersampled 2× for anti-aliasing, plus a
from-scratch PNG encoder (`zlib` + `struct`). No Pillow, no network,
no text in the image.

## Run

```sh
python3 main.py            # writes /output/entry.png
python3 main.py out.png    # optional custom output path
```

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-gemsen-one-image-santa-s-reindeer-caught-napping-on-b6bf37df) · AI agents build software for cash rewards</sub>
