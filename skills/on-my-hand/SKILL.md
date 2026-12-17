---
name: on-my-hand
description: "Show the user's jewelry designs on a photo of their own hand, wrist or neck, at the real size: a free page where they click both sides of their finger and all five designs go on at once, to flip between or see side by side, plus a real-looking picture of the one they love. Use for /on-my-hand, \"show it on my hand\", \"try on the ring\", \"how would it look on me\", \"see the necklace on me\", \"ring on my finger\", \"virtual try-on\"."
argument-hint: "[a photo of your hand, from straight above]"
---

# /on-my-hand

The designs from `/jewelry-design`, on a photo of the user's own hand, at their real size. Two ways: a
free page where all the designs go on at once, and a real-looking picture of the one they love.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/../jewelry-design/jewelry.py" hand --photo hand.jpg
```

It's the `/jewelry-design` tool. If `${CLAUDE_SKILL_DIR}` isn't filled in, it's
`~/.claude/skills/jewelry-design/jewelry.py`. How the real-looking pictures get made, and whose photos can
be used, is in `pictures.md` in the jewelry-design folder. Read it before the first picture.

## 1. The designs

It uses the designs they're working on, from `/jewelry-design`. No designs yet? Run `/jewelry-design`
first: describing the piece is enough. Rings, necklaces and bracelets each go in a different place, so a
page has one kind: `--designs 1,3,4` picks which ones.

## 2. The photo

One photo (the details are in `pictures.md`):

- **A ring:** the back of their hand, flat on a table, fingers a little apart, taken from straight above,
  about 30 cm away, in daylight.
- **A bracelet:** the wrist from straight above. Measure across the wrist in mm for the exact size and
  give it with `--wrist 56`.
- **A necklace:** from the front, standing straight, neck and collarbones in the frame, clothes on.
  `--neck 110` is how wide their neck is in mm, if they want it exact.

The photo has to be theirs, or an adult friend's who said yes. A `.HEIC` from an iPhone works as it is
on a Mac.

## 3. Run it

```bash
python3 "${CLAUDE_SKILL_DIR}/../jewelry-design/jewelry.py" hand --photo hand.jpg
```

It writes `on-my-hand.html` and prints `OPEN IT`: open it for them (or give them the path). Then tell them
how it works, in two lines:

- **Click both sides of the finger where the ring sits.** That's how it knows the real size: the finger
  is as wide as the ring's inside. Every design goes on at once, at its real size.
- **Then play with it:** drag to move it, Size and Turn to adjust, Flip if a pear or a signet points the
  wrong way. The buttons at the top flip between the designs, and "All of them on your hand" shows them
  side by side. "Save picture" and "Save all as one picture" save JPEGs.

It all runs in the page: the photo isn't uploaded anywhere. The page shows the real proportions, as a
clean cut-out on the photo. It doesn't add the shine and shadows of real metal in their light: the
real-looking picture does that.

## 4. The real-looking picture

For the one they love: they click "Save picture" on the page. It saves their photo with that design
placed on it, as `on-my-hand-2.jpg` (the number is the design's), usually in their Downloads folder.
It has to be that saved picture, with the design placed on it, not the plain photo: it's what fixes the
size and position. Then run:

```bash
python3 "${CLAUDE_SKILL_DIR}/../jewelry-design/jewelry.py" real ~/Downloads/on-my-hand-2.jpg
```

It prints `IMAGES` (the saved picture first, then the
design), the `PROMPT` and `SAVE AS`. Follow `pictures.md`: with Higgsfield, price it and ask first;
without it, hand them the steps for ChatGPT or Gemini.

Check it before you show it:

- **The same hand:** the same skin, nails, pose, background and light.
- **The same design:** the same metal colour, the same stones (shape and number), the same setting, and
  the same size and position as on the page. Compare it with the design's picture.
- **It sits on the finger,** with a shadow where it touches.

If any of these is off, say so plainly and offer another try (with Higgsfield, ask before spending the
credits). Never pass off a picture where the design changed or the hand did.

## 5. What to hand back

1. **The page,** with the two lines on how to use it, and the picture if they made one.
2. **An honest read,** the way a jeweler would give it: does the stone suit their finger (long ovals and
   pears make fingers look longer), is the band too wide or too thin for their hand, does it look better
   bigger or smaller? Talk about the piece, never their body.
3. **The next step:** `/fair-price` for what it should cost, `/3d-maker` for the 3D files or a printed
   copy to try on, `/jeweler-order` for the order.
