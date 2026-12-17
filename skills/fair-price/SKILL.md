---
name: fair-price
description: "Work out what a ring, necklace or bracelet should cost, so the user never gets ripped off: the exact weight of metal in their design and what it's worth at today's price, what comparable settings and stones really sell for (with links), a fair price range, whether a jeweler's quote is fair, and the tricks that pad a price. Use for /fair-price, \"how much should this ring cost\", \"is this quote fair\", \"am I being ripped off\", \"engagement ring price\", \"what's the gold in it worth\"."
argument-hint: "[the design, or a quote you were given]"
---

# /fair-price

What the piece should cost. The tool knows exactly how much metal is in the design, because it's a real
3D model at their size: that gives the exact value of the gold or platinum in it at today's price. You
find what comparable settings and stones really sell for, and the tool turns it all into a fair range and
a verdict on any quote.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/../jewelry-design/jewelry.py" price --spot 2650 --setting 450-1100 --stones 900-1500 --quote 3400
```

It's the `/jewelry-design` tool. If `${CLAUDE_SKILL_DIR}` isn't filled in, it's
`~/.claude/skills/jewelry-design/jewelry.py`.

## 1. The design

It prices the design they picked (`jewelry.py use 2`, or `price 2` for design 2). Came with a quote for a
piece from a shop instead? Ask for the details on the quote or the listing (the metal, the band width,
the stone's shape, carats, colour, clarity and certificate), write it up as one design the way
`/jewelry-design` does, and run `design` on it first, so the weight is right. Their real size matters
too: a bigger ring has more metal.

## 2. Find the prices

Look these up on the web, on the day. Every number you use needs a link to where you found it.

1. **Today's metal price,** an ounce, in their currency: gold, platinum or silver, from a live price
   page (a bullion dealer or a financial site). Note the time: it changes every day.
2. **Comparable settings:** three real listings for a setting like theirs, in the same metal, sold
   without the centre stone (a "setting only" or "semi-mount"). Mix the kinds of seller: a big online
   jeweler, an independent maker and a local jeweler's site. Close is fine: the same style and a similar
   band width.
3. **The stones,** if it has any. For a diamond: the same shape and carats, lab-grown or natural (they're
   very different prices), and the same grades: colour (G to H is the usual pick), clarity (VS1 to VS2),
   cut (excellent or ideal), with a certificate (IGI or GIA for lab-grown, GIA for natural). Three real
   listings from sellers that show the certificate. For a coloured stone: the same gem, size in mm and
   colour, and whether it's natural or lab-made. For a halo or pave, the small stones are usually in the
   setting's price: check the listing says so.

Price checks only: never buy, reserve or contact anyone.

## 3. Run it

```bash
python3 "${CLAUDE_SKILL_DIR}/../jewelry-design/jewelry.py" price --spot 2650 --setting 450-1100 --stones 900-1500 --quote 3400
```

- `--spot` is today's price an ounce. One number is for the design's metal. To compare metals (gold
  against platinum is a common question), give each one: `gold=2650,platinum=980,silver=31`.
- `--setting` and `--stones` are the lowest and highest of what you found. `--stones` covers every stone
  that isn't in the setting's price: for a three-stone ring, the centre and both side stones together.
- `--quote` is a price they were given, if they have one. `--currency` changes the sign (`--currency £`).

It prints the metal's weight and what the gold (or platinum, or silver) in it is worth today, the weight
and value in other metals, the setting with how much of it is metal and how much is making and margin,
the stones, the fair price range and, with a quote, the verdict: TOO LOW, GOOD, FAIR, A LITTLE HIGH or
HIGH, by how much.

## 4. Hand it back

1. **The fair price,** the range, with a link for every number. Say plainly which part is exact (the
   metal's weight and its value today) and which is a range (the making, the margin and the stones,
   from real prices on the day).
2. **The verdict on their quote,** if they have one, and what to ask about if it's high.
3. **The checklist,** for any quote:
   - **The metal's weight in grams, in writing.** Then you can check it: this tool's weight is the
     benchmark for their design. A much lighter ring is a thinner, cheaper one.
   - **Solid, not plated.** "Gold plated", "vermeil", "gold filled" and "gold tone" are a thin layer of
     gold over another metal, and worth far less than solid gold.
   - **Hollow bands** look the same and weigh less. Ask if it's solid all the way through.
   - **Lab-grown or natural,** in writing. A lab diamond costs a fraction of a natural one, and they
     look the same.
   - **The certificate,** with its number, from IGI or GIA. Look the number up on the lab's own site and
     check the carats and grades match.
   - **Centre stone or total carats.** "1 carat total" (TCW) can be a 0.5 carat centre and a lot of tiny
     stones: a much cheaper ring than a 1 carat centre stone.
   - **White gold is plated** with rhodium to look bright white, and needs replating every year or two.
     Ask what that costs. Platinum doesn't.
   - **An appraisal isn't a price.** Insurance appraisals are often well above what it's worth, so a
     "worth $8,000, yours for $4,000" means nothing.
   - **What's included:** resizing, a warranty, cleaning, insurance, and the CAD design fee.

Then the next step: `/jeweler-order` to ask two or three jewelers for a quote with the design, and
`/3d-maker` for the files that make the quote exact.
