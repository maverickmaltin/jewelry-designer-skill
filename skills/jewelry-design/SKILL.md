---
name: jewelry-design
description: "Design any ring, necklace or bracelet the user describes: engagement rings, wedding bands, signet rings, pendants, bangles and cuffs, in any metal and stone, as five different versions to pick from. Each one is a real 3D model at their exact size, with pictures, the stone's size in millimetres and the metal's weight. Use for /jewelry-design, \"design me a ring\", \"engagement ring ideas\", \"design a necklace\", \"custom jewelry\", \"what ring should I get\", \"make me a bracelet\"."
argument-hint: "[the piece you want: ring, necklace or bracelet, the stone, the metal, your size]"
---

# /jewelry-design

The user describes the piece they want, and you design five versions of it. Each one is built as a real
3D model at their exact size, so it isn't a mood board: the stones are the right size in millimetres,
the band is the right width and thickness, and the metal has a real weight. The other skills use the same
models: `/on-my-hand` puts them on a photo of their hand, `/fair-price` prices them, `/3d-maker` makes
the files a jeweler or a 3D printer works from, and `/jeweler-order` writes the order.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/jewelry.py" design designs.json
```

If `${CLAUDE_SKILL_DIR}` isn't filled in, it's `~/.claude/skills/jewelry-design/jewelry.py`. On Windows,
type `python` instead of `python3`. It needs nothing installed.

## 1. What they want

If they gave you a sentence like "an engagement ring with an oval diamond and a thin gold band", don't
ask anything: design it, and say what you picked for what they didn't say. Otherwise ask only what's
missing, in one short message:

- **The piece:** a ring (with a stone), a band, a signet ring, a pendant, a bangle or a cuff.
- **The stone:** its shape, its size (in carats, or millimetres for coloured stones) and what it is
  (diamond, lab diamond, moissanite, sapphire and so on). No size given: 1 carat for an engagement ring.
- **The metal:** 9k, 10k, 14k, 18k or 22k gold in yellow, white or rose, platinum, palladium or sterling
  silver. "Gold" with no number is 14k yellow gold.
- **Their size.** A ring is made to one size, so this matters. If they don't know it, use US 6.5 for now,
  say so, and tell them how to find it: measure across the inside of a ring that fits them, in mm, or
  have any jeweler size them for free. `size` turns any size into every system:

  ```bash
  python3 "${CLAUDE_SKILL_DIR}/jewelry.py" size "UK N"
  ```

  It reads US (`7`, `US 6.5`), UK (`N`, `M½`), EU (`54`), `17.3mm` (across the inside) and `54mm round`.
  Use the size they give. For a band 6 mm wide or more, tell them wide bands fit tighter, so many people
  go half a size up, and a jeweler's wide-band sizer settles it. Change it only if they say so.
- **A budget,** if they have one. It changes the stone more than anything else.

## 2. Write five versions

Write the five designs to `designs.json` in the folder they're working in. Make them really different
from each other, and every one true to what they asked: change the setting, the stone's orientation, the
band's shape and width, a halo or pave. Keep what they were sure about (an oval diamond, a thin gold
band) the same in all five. Give each one a short `why`: what makes it different, in plain words.

```json
[
  {"name": "Classic oval solitaire", "piece": "ring", "metal": "14k yellow gold", "size": "US 6.5",
   "stone": {"shape": "oval", "carat": 1.5, "gem": "lab diamond"}, "setting": "4 prongs",
   "band": {"width": 1.8, "thickness": 1.6, "profile": "comfort"},
   "why": "The simplest version: nothing takes attention from the stone."}
]
```

What each design can have:

| Field | What it takes |
| --- | --- |
| `name`, `why` | A short name, and what makes it different |
| `piece` | `ring` (with a stone), `band`, `signet`, `pendant`, `bangle`, `cuff` |
| `metal` | `14k yellow gold`, `18k white gold`, `9k rose gold`, `22k yellow gold`, `platinum`, `palladium`, `sterling silver` |
| `size` | A ring size (above). Bracelets: `small`, `medium`, `large`, `64mm` (inside), `60x48mm` (a cuff). Pendants: the disc or stone size in mm |
| `stone` | `{"shape", "carat" or "mm", "gem"}`. Shapes: round, oval, cushion, princess, emerald, asscher, radiant, marquise, pear, heart. `mm` takes `6.5` or `8x6`. Add `"ratio": 1.5` for a longer oval, pear or marquise |
| `setting` | One of: `4 prongs`, `6 prongs`, `bezel` (a smooth rim), `halo`, `three stone` (set in prongs). A pear, heart or marquise can get one more prong than asked, to guard its point: the tool says so |
| `side_stones` | For three stone: `{"shape", "carat"}`. Default: round (emerald cut beside an emerald cut), 30% of the centre's carats |
| `orientation` | `east-west` turns the stone sideways across the finger |
| `point` | A pear points to the fingertip; `"wrist"` turns it round |
| `pave` | Small stones set in the band: `half` (the top half), `shoulders`, `full` (all the way round, an eternity band). `pave_mm` sets their size (default 1.3) |
| `halo_mm`, `halo_gem`, `pave_gem` | The small stones' size and gem (default: diamond, or lab diamond or moissanite to match the centre) |
| `band` | `{"width", "thickness", "profile"}` in mm. Profiles: `comfort` (rounded inside), `flat`, `d-shape`, `knife-edge`, `round`. `top_width` and `top_thickness` taper it to the top |
| `face` | A signet's face: `{"shape": "oval", "round", "square", "octagon" or "rectangle", "length", "width"}` in mm |
| `style` | A pendant: `solitaire` (a stone on a bail), `disc`, `oval`, `heart`, `bar`, `tag`. `length` and `height` for a bar, `thickness` for a plate |
| `stones` | A bangle, cuff or bar's stones along it: `{"count", "mm", "gem"}` |
| `chain` | A pendant's chain length, like `18 in` |
| `engraving` | Words to engrave. It goes on the order and the spec; it isn't cut into the 3D model |
| `finish` | Polished, brushed or hammered, for the order |

Good starting sizes, if they didn't say: a thin band 1.6 to 2 mm wide, an everyday band 2 to 3 mm, a
men's band 5 to 6 mm, about 1.5 to 1.8 mm thick. Under 1.5 mm wide or 1.2 mm thick is too fragile for a
ring worn every day: the tool flags anything under 0.8 mm.

## 3. Run it

```bash
python3 "${CLAUDE_SKILL_DIR}/jewelry.py" design designs.json
```

Add `--size "US 7"` to make all five that size. For each design it prints the piece, the metal, the size
in every system, the band, the stones with their size in millimetres, the setting and the metal weight.
It writes two pictures of each (`1-classic-oval-solitaire.png` and the view from above), and
`designs.html`, a page with all five side by side. Open the page for them with the `OPEN IT` line (if
you can't open files on their computer, give them the path).

## 4. Look before you show them

Open every picture and check it matches what you meant: the stone's shape, colour and size, the setting,
the band. If one isn't right, change `designs.json` and run it again. These are pictures of the real 3D
models, so they show the real proportions. They're not photos: real metal and stones show more shine
and sparkle.

## 5. Hand it back

1. **The page with all five,** and one line each on what makes it different.
2. **What you picked for them,** if they didn't say (the size, the carats, the metal).
3. **The next step.** Ask which one they like, then pick it: `jewelry.py use 2`. Then:
   - `/on-my-hand` to see all five on a photo of their own hand (or wrist or neck), at real size.
   - `/fair-price` for what it should cost.
   - `/3d-maker` for the 3D files: for a jeweler, or to 3D print a copy to try on.
   - `/jeweler-order` to write up the order for a jeweler.

If they want changes ("thinner", "a bigger stone", "try platinum"), change those designs and run it
again. Keep the version they liked.

## What it can and can't model

It models the shapes that decide how a piece looks and fits: the stones at their real size, prongs,
bezels, halos, pave, three-stone settings, every band shape, signet faces, pendants and bracelets.
Fine detail like milgrain, filigree, twisted or split shanks, hidden halos and engraving patterns isn't
in the 3D model. If they want one of those, design the nearest base, and put the detail in the order
notes for the jeweler, who adds it.

**Originals only.** Designs inspired by a style are fine. Don't copy a brand's signature design (its
logo, its screws, its exact name), and don't put a brand's name on a design.

**One piece per folder.** Running `design` again replaces the set of designs it's working on (the old
pictures stay in the folder). For a different piece, like a necklace after the ring, work in a new
folder. `jewelry.py status` shows the designs and which one is picked. The designs are saved in the folder
they're working in; `~/.claude/jewelry-designer/` only remembers which ones they're working on.
