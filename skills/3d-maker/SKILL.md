---
name: 3d-maker
description: "Turn the user's jewelry design into a real 3D model at their exact size, so any jeweler can make it and they can 3D print a copy to try on first: STL files in millimetres, a 3D viewer they can spin in the browser, the metal's weight in every metal, every stone's size, and the checks a jeweler makes (it fits, nothing pokes into the finger, nothing too thin). Use for /3d-maker, \"make a 3D model of my ring\", \"STL file\", \"3D print a ring\", \"CAD for my jeweler\", \"print a copy to try on\"."
argument-hint: "[the design, and your real size]"
---

# /3d-maker

The design becomes a real 3D model, at their exact size, built the way a jeweler builds one: the band, the
head, the prongs or bezel and every stone, as closed solids in millimetres. It's the file a jeweler can
quote and make it from, and a 3D printer can print, so they can try a copy on before anything is made in
gold.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/../jewelry-design/jewelry.py" model --size "US 7"
```

It's the `/jewelry-design` tool. If `${CLAUDE_SKILL_DIR}` isn't filled in, it's
`~/.claude/skills/jewelry-design/jewelry.py`.

## 1. The design and the size

It models the design they picked (`jewelry.py use 2`, or `model 2` for design 2). No design yet? Ask what
they want and design it with `/jewelry-design` first: a sentence is enough.

**The size has to be theirs.** A ring is modelled to the exact inside size, so ask for it if they haven't
given it (`/jewelry-design` has how to find it), and pass it with `--size`: `US 7`, `UK N`, `EU 54`,
`17.3mm` across the inside. Use the size they give: if they went half a size up for a wide band in
`/jewelry-design`, ask which one they want made. A bracelet takes `--size 64mm` (inside), or `60x48mm` for a cuff. If the tool
prints `NOTE SIZE: this is a stand-in size`, they haven't given it yet.

## 2. Run it

```bash
python3 "${CLAUDE_SKILL_DIR}/../jewelry-design/jewelry.py" model --size "US 7"
```

It prints:

- **The checks,** the ones a jeweler or a printer would make: `CLOSED` (every part is a closed solid,
  which printers and CAD programs need), `FITS` (the inside is exactly their size, measured on the
  model), `FINGER` (nothing pokes into the finger), `HEIGHT` (how high it sits) and `THICKNESS` (the
  thinnest metal, flagged under 0.8 mm). If one fails, it says `WARNING`: change the design and run it
  again before anyone uses it.
- **The weight** of the metal, in their metal and in 14k, 18k, platinum and silver: the same design
  costs very differently in each.
- **Every stone** with its size in millimetres, and the total carats (if it has stones).
- **The files:** `-print.stl` (the whole piece: to print, or for the jeweler), `-metal.stl` (only the
  metal) and `-stones.stl` (only the stones, at their exact sizes, if it has any), four pictures (product, from
  above, front and side), and the `3D VIEWER` page.

Open the viewer for them with the `OPEN IT` line (or give them the path). They can turn it round with a
drag, zoom, and hide the stones to see the setting.

## 3. To have it made

The `-print.stl` is what a jeweler's CAD designer starts from: they open it, check it, cut the stone
seats, join the parts and get it ready to cast. Most custom jewelers work from files like this; one who
doesn't can work from a printed copy and the order sheet. `/jeweler-order` writes the order and the
email, with these files to attach.

## 4. To print a copy to try on

The files are in millimetres, at the real size. Tell them:

- **Print it at 100%, in millimetres.** If the slicer (the printer's app) shows it tiny or huge, it read
  the units wrong: set the units to mm, or the scale to 100%.
- **A resin printer** prints a ring best: the prongs and the stone come out crisp. **A filament
  printer** (FDM) works for the size and feel, with rougher detail: thin prongs may not come out.
- **Let the slicer add supports** under the stone's setting. On a filament printer, lay the ring on the
  bed with its hole facing up: the inside comes out roundest.
- **Printed holes often come out a touch small,** by a tenth of a millimetre or two. If the copy feels
  tight, sand the inside lightly before deciding it's the wrong size.
- **No printer?** A library or makerspace near them may have one. Online 3D printing services print
  from the STL in resin or plastic, and some cast it in silver or gold. Offer to find two or three and
  compare their prices for this file (price checks only: they place any order themselves). For a piece
  with stones, have it made by a jeweler: casting services don't set stones.

The parts overlap as separate closed solids. Slicers join them by themselves, and a CAD program joins
them with one click (a boolean union). The stone seats aren't cut into the metal: the jeweler cuts them
when setting the stones.

## 5. What to hand back

1. **The viewer,** and the checks in plain words ("it's exactly a US 7 inside, nothing pokes into your
   finger, and the thinnest part is the 1.1 mm prongs, which is normal").
2. **The weight and what it means:** the metal is part of the price, so the weight lets them check a
   quote (`/fair-price`).
3. **The files and what each is for,** with the folder they're in.
4. **The next step:** print a copy to try on, or `/jeweler-order` to send it to a jeweler.

A 3D model is a starting point for the jeweler, not the final piece: they'll refine it, and a polished
metal ring comes out a hair different from the file.
