# NuriGenesis

[한국어](README.ko.md)

> What if Earth's first beings had been AI instead of organic life?

Nuri is an artificial-life simulation. Residents with small neural-network brains are placed in a world of land, water, weather and plants. They are given a body and a set of raw actions with no meaning attached. Nothing tells them to eat, to survive or to reproduce.

**The one rule of the design:** if it is a fact about the body or the world, the residents get it. If it is about what they should want, they do not.

**Status:** work in progress. The rules of the first edition are in place, but the long main run has not started and the numbers are not tuned. Nothing here is a result to interpret yet.

## What is in the world

**The world** (`nuri/planet.py`)
- Randomly generated continents with height, rivers, lakes and a sea that gets deeper away from the shore
- Temperature by latitude and height, seasons, day and night, rain and flowing water
- Plants that carry genes, spread, compete, and may produce poison. Nutrients cycle through the soil

**The residents** (`nuri/life.py`)
- **Brain:** a small feed-forward network, about 230 inputs, up to 32 hidden units, 18 outputs (9 actions, 8 memory cells, swallow). Brain size is a gene and each unit costs upkeep
- **No learning during life.** A child is a copy of its parent with noise. Reproduction is asexual
- **Body:** residents are born small and grow by eating. A larger body bites more and stores more, and costs more to keep alive. When energy runs out the body burns its own flesh
- **Senses:** a forward cone of sight (5 × 5 cells, the angle is a gene), smell from eight directions, the water depth around them, and whether they feel cold or hot
- **Actions:** walk forward, turn, use the mouth, bite, sniff, and a few more. What each one is for is left to evolution
- **Water:** residents dry out and must drink fresh water. Shallow water can be waded, deep water needs swimming ability, which is a gene with upkeep
- **Food:** plants, other residents (biting) and corpses. A diet gene sets how much energy is recovered from plants or from meat
- **Memory:** up to 8 cells the brain writes each turn and reads the next. What to write is up to the brain

Runs are deterministic: the same world number and resident number give the same history.

## Layout

| Path | What it is |
|---|---|
| `nuri/planet.py` | The world |
| `nuri/life.py` | The residents |
| `nuri/planet_gpu.py`, `nuri/life_gpu.py` | The same rules computed on a graphics card |
| `nuri/planet_replay.py` | Writes the recording files (`.nurw`) the viewer reads |
| `nuri/settings.py`, `configs/` | Settings files (TOML). `configs/1판.toml` is the first edition |
| `make_life.py` | Runs a world with residents |
| `grow_world.py`, `make_world.py` | Grow a world with plants only, to put residents on later |
| `NuriViewer/` | Unity project of the viewer (`Assets/Scripts/WorldViewer.cs`) |
| `tests/check_determinism.py` | Checks that the same numbers give the same run |
| `docs/` | List of settings (Korean) |
| `NURI_DESIGN.md` | Design (Korean) |
| `nuri/core.py`, `experiments/` | The first small world and its experiments |

## Running it

Python 3.12 or later. `numpy` is required. PyTorch with CUDA is optional and only used with `--gpu`.

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python make_life.py --seed 1 --plant-years 10 --years 8
```

This grows plants for 10 years, places residents and runs 8 more years on a 256 × 256 world. Output goes to `runs/life/seed1/`, which is not part of the repository.

Useful options:

| Option | Meaning |
|---|---|
| `--seed N` | World (map) number |
| `--life-seed M` | Resident number: first brains, positions and mutations |
| `--size 512` | World size |
| `--pop 1200` | Number of residents at the start |
| `--years 0 --pieces` | Run without an end, recording in half-year pieces |
| `--gpu` | Compute on the graphics card |
| `--config FILE` | Read settings from a TOML file |
| `--set name=value` | Change a single resident setting |

`python make_life.py --help` lists everything. Help text follows the computer's language (Korean or English); set `NURI_LANG=en` or `NURI_LANG=ko` to choose. Messages printed during a run follow the same language.

### What it needs

There is no tested minimum: it has only been run on one computer (Ryzen 5 9600X, 64 GB of memory, RTX 5060 Ti 16 GB, Windows 11). What was measured there, for the 512 × 512 world of `configs/1판.toml` with 1,200 residents at the start:

| | Without a graphics card | With `--gpu` |
|---|---|---|
| Needs | Python and `numpy` | PyTorch with CUDA, an NVIDIA card |
| Speed | about 5 turns a second | about 22 turns a second |
| 100 years (400,000 turns) | about 22 hours | about 5 hours |
| Memory | 0.44 GB at most | not measured |

The thing to watch is the disk, not the processor. A recorded year of the 512 world takes about 1.3 GB, so 100 years took 133 GB. A run with no end keeps the most recent `recent_gb` (300 GB in that file) and deletes older pieces; lower it, or pass `--recent-gb`, if the disk is smaller. Start with the small example above to see how your computer does.

The viewer needs Unity 6. What it needs beyond that has not been measured.

## Watching it

Open `NuriViewer/` with Unity 6 and press Play. The viewer lists the recordings under `runs/`. Its language follows the computer and can be changed in the menu (Korean / English).

| Input | Action |
|---|---|
| Space | Play / pause |
| ← → | One frame |
| Wheel, drag | Zoom, move |
| Click a resident | Follow it and open its panel (sight, brain, actions, memory, genes) |
| 1 to 4 | Look / temperature / plants / terrain |
| ESC | Menu: recordings, help, settings |
| Target button | Spectator camera: picks a resident to follow and moves on when it dies |

The viewer uses the [Pretendard](https://github.com/orioncactus/pretendard) font under the SIL Open Font License 1.1.

## Questions you can test with it

Nuri has no results to report yet. What it offers is a world where a question can be turned into a setting and run.

**What works today**

- **Remove or freeze an ability.** Every gene has a switch. `has_swim = false` removes swimming from the world, `evolve_fur = false` keeps fur at its starting value. You can ask what changes when an ability is missing or cannot evolve
- **Separate the map from luck.** The map number (`--seed`) and the resident number (`--life-seed`) are independent, and a run repeats exactly on the same device. Run one map with several resident numbers, or the reverse, to see which of the two decided an outcome
- **Change any number.** About 200 numbers of the world and the residents sit in one TOML file, each with a line saying what it means (`configs/1판.toml`, full list in `docs/설정_목록.md`). A few can also be changed on the command line with `--set`
- **Isolate a population.** `--island` adds an island across the sea and `--settle-year` moves residents onto it, for questions about isolation and founders
- **Read what happened.** Each run writes half-year statistics as JSON lines, full recordings that the viewer replays, a kept sample every 100 years, and a timelapse of the whole history

**Planned**

- The long main run of the first edition, with its statistics in this repository
- A statistics dashboard that overlays two or more worlds
- A goal switch, off in the main run: reward a chosen behaviour (for example moving north) and compare with a world that has no goal
- Creating a world and editing its settings from the viewer

**Possible with small changes** (our estimate, not tried)

- **A new gene.** The existing genes follow one pattern (a starting value, a mutation size, a spread, an evolve switch and a remove switch), so a new one mostly repeats it
- **A new measurement.** The half-year statistics are built in one place in `make_life.py`

## Words used here

| Word | Meaning |
|---|---|
| Nuri (누리) | An old Korean word for "world" |
| Resident | One creature in the world |
| Edition | A fixed set of rules and numbers. Once an edition's main run starts, its rules are not changed |
| Piece | Half a year of recording in one file |
| Timelapse | One frame per piece, kept for the whole life of a world |

## License

[MIT](LICENSE). The Pretendard font in `NuriViewer/Assets/Resources/Fonts/` has its own license (SIL Open Font License 1.1), kept next to it. The voice clips in `NuriViewer/Assets/Resources/Sfx/voice/` and `Sfx/voice_calm/` are not MIT either: they are AI-generated (ElevenLabs), may not be used to train AI models, and may not be redistributed apart from the viewer. The terms are in the `LICENSE.txt` in each folder.

## Contact

Donghoon Lee (ithan): ithan9237@gmail.com
