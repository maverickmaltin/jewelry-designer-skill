---
name: jeweler-order
description: "Write up the order for a jeweler: a printable order sheet with the design's pictures, exact size, metal and weight, every stone in millimetres and the 3D files to attach, plus a ready-to-send email asking for a quote that the user sends themselves. It also helps find jewelers who make custom pieces. Use for /jeweler-order, \"write the order for my jeweler\", \"email a jeweler\", \"get a quote for my ring\", \"order a custom ring\", \"send my design to a jeweler\"."
argument-hint: "[the jeweler's name and email, your budget and when you need it]"
---

# /jeweler-order

Everything a jeweler needs to quote and make the piece, in the form they're used to: an order sheet with
pictures, the exact size, the metal and its weight, every stone in millimetres, and the 3D files. Plus the
email asking for a quote, which the user sends themselves.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/../jewelry-design/jewelry.py" order --to dana@example.com --jeweler Dana --name "Sam" --budget '$2,500' --deadline "1 March"
```

It's the `/jewelry-design` tool. If `${CLAUDE_SKILL_DIR}` isn't filled in, it's
`~/.claude/skills/jewelry-design/jewelry.py`.

## 1. The design and its 3D files

The order is for the design they picked (`jewelry.py use 2`, or `order 2`). It needs the 3D files first,
so the order and the files match: `order` stops with a message until `jewelry.py model` has been run for
this design at this size. Run `/3d-maker` first if they haven't. Check the size is
their real size, not the US 6.5 stand-in: a jeweler makes it to the number on the sheet.

## 2. Who it's for

Ask, in one message:

- **The jeweler:** their name and email (the email greets them by first name). No jeweler yet? Offer to find some: look up three jewelers near
  them who make custom pieces from a customer's design or CAD file (often called bench jewelers, or
  custom or CAD jewelers), with good reviews and photos of their own work. Give each one's site, what
  they're known for and how to reach them. Getting two or three quotes is normal and worth it.
- **Their name,** for the sign-off.
- **A budget and a date,** if they have them.
- **Anything the model doesn't show,** for the notes: an engraving inside, milgrain edges, a brushed
  finish, a stone they already have (with its measurements).

## 3. Run it

```bash
python3 "${CLAUDE_SKILL_DIR}/../jewelry-design/jewelry.py" order --to dana@example.com --jeweler Dana --name "Sam" --budget '$2,500' --deadline "1 March" --notes "Engrave 'S + M' inside"
```

`--subject` changes the subject, and `--body my-email.txt` uses their own words for the email. It
writes two pages in the folder they're working in, and prints:

- `ORDER SHEET`: `order-sheet.html`, the order with the pictures, the spec, the stones, the files and
  what to confirm before it's made. To send it as a PDF, they open it and print it to PDF (in the print
  box, choose Save as PDF).
- `EMAIL`: `order-email.html`, the email, with buttons that open it in Gmail, Outlook or their mail app,
  and a button to copy it.
- `ATTACH`: the files to attach: the 3D files and the order sheet.
- The subject and the email itself, so you can show it to them in the chat too.

## 4. Hand it back

1. **The email,** as text in the chat, so they can read it, and the email page to send it from.
2. **What to attach:** the `ATTACH` list, with the folder it's in.
3. **How to send it:** they open the email page, click their email, attach the files and send it
   themselves. Never send it for them. If they'd like it as a draft in their email and you have an email
   tool, you can make an unsent draft, and they attach the files and send it.
4. **What to ask for in return:** a written quote broken down into the metal (with its weight), each
   stone (with its certificate), the making and anything else; a CAD picture or a printed model to
   approve before it's cast; how long it takes; the deposit and the resizing and warranty terms. The
   order sheet already asks for these. Check the quote with `/fair-price`.

## Good to know

- **Most custom jewelers work from a CAD file.** The 3D files here give them the exact shape and size,
  so the quote is exact and the CAD work is quicker. They'll still refine it (they cut the stone seats,
  join the parts and make it ready to cast), and many charge a CAD fee for that.
- **Their own size check wins.** A jeweler sizing their finger is more accurate than any measurement at
  home. If it changes, run `/3d-maker` again with `--size`.
- **Nothing gets sent, paid or booked** by this skill. Any deposit or payment is between them and the
  jeweler.
