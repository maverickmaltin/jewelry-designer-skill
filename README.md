# The Jewelry Designer skill

**Turn Claude into your own jewelry designer. It designs your dream ring and shows it on your own
hand.** It's completely free, and it's not just one skill. It's 5 of them, and every one does a different
job:

- **Any ring, necklace or bracelet.** Describe it, and it designs five versions: engagement rings,
  wedding bands, signet rings, pendants, bangles and cuffs, in any metal and stone, each one a real 3D
  model at your exact size.
- **On your actual hand.** One photo of your hand, and all five go on it at their real size, to flip
  between or see side by side. Plus a real-looking picture of the one you love.
- **What it should cost.** It knows exactly how much gold is in your design, checks what comparable
  settings and stones really sell for, and tells you if a quote is fair, so you never get ripped off.
- **The order for the jeweler.** An order sheet with the pictures, your size and every stone in
  millimetres, and the email asking for a quote, ready for you to send.
- **The 3D maker.** It turns your design into a real 3D model, so any jeweler can make it for you, and
  you can even 3D print a copy to try on first.

Free and MIT. No signup, no API key. **Your photos stay on your computer, and nothing gets sent, spent or
ordered until you say yes.**

## Install in 30 seconds

1. Open the **Claude desktop app** and choose **Code**. Under the message box, keep **Local** picked
   and choose a folder.
2. Paste this in and press Enter:

```
https://github.com/maverickmaltin/jewelry-designer-skill
Install this skill, then confirm /3d-maker works.
```

Just the link and "install this skill" works too. Then start a new Code chat and type
`/jewelry-design`.

You need a paid Claude plan (Pro or higher), because the Code tab isn't on the Free plan. It has to
be **Code**: pasting the link into a normal chat doesn't install anything.

### What "install this skill" does

It puts the 5 skill folders in `~/.claude/skills/`, where Claude Code finds your skills in every
session. On a Mac, Linux, or Windows with Git Bash, that's one command, and it doesn't need Git:

```bash
mkdir -p ~/.claude/skills && cd ~/.claude/skills && curl -fsSL https://github.com/maverickmaltin/jewelry-designer-skill/archive/refs/heads/main.tar.gz | tar -xz && cp -R jewelry-designer-skill-main/skills/* . && rm -rf jewelry-designer-skill-main && ls -d jewelry-design on-my-hand fair-price jeweler-order 3d-maker
```

It downloads this repo, copies the 5 skill folders across, deletes the download and lists what's
installed: `jewelry-design`, `on-my-hand`, `fair-price`, `jeweler-order` and `3d-maker`. To check the
tools work:

```bash
python3 ~/.claude/skills/jewelry-design/jewelry.py size "US 7"
```

A line that starts `SIZE` means it worked. Claude, if you're installing this for someone: first check
whether `~/.claude/skills/` already has a folder with one of those 5 names that isn't from this pack, and
ask before replacing it. Then run those two commands, and tell them to type `/jewelry-design` in a new
Code chat, or `/reload-skills` in this one.

After that:

- **New skills show up in a new Code chat.** If typing `/jew` shows nothing, start one, or type
  `/reload-skills`.
- **Python 3 runs the tools.** Check with `python3 --version`. On a Mac, if it's missing, a box from
  Apple offers to install it for free. Click Install, wait, and try again.
- **To update**, run the same command again. The designs you're working on, remembered in
  `~/.claude/jewelry-designer/`, are left alone.
- **To remove it all**, say "remove the jewelry designer skills", or run
  `rm -rf ~/.claude/skills/{jewelry-design,on-my-hand,fair-price,jeweler-order,3d-maker} ~/.claude/jewelry-designer`.
  Your designs and files stay in the folders you made them in.

## The 5 skills

| Command | What it does |
| --- | --- |
| `/jewelry-design` | Designs any ring, necklace or bracelet you describe, as five different versions to pick from. Each one is a real 3D model at your exact size, in any of 16 metals and 24 stones, with pictures, the stones' sizes in millimetres and the metal's weight. It converts any ring size (US, UK, EU, millimetres). |
| `/on-my-hand` | Puts the designs on a photo of your hand (or wrist, or neck) at their real size. A free page where you click both sides of your finger and all five go on at once, to flip between or see side by side, plus a real-looking picture of the one you love. |
| `/fair-price` | What it should cost: the exact weight of metal in your design and what it's worth at today's price, plus what comparable settings and stones really sell for, with links. A fair range, a verdict on any quote, and the tricks that pad a price. |
| `/jeweler-order` | Writes up the order: a printable sheet with the pictures, your size, the metal and its weight and every stone in millimetres, and the email asking for a quote, with buttons for Gmail and Outlook. You attach the files and send it yourself. It can find custom jewelers near you, too. |
| `/3d-maker` | Turns your design into a real 3D model at your exact size: STL files in millimetres for a jeweler or a 3D printer, a 3D viewer you can spin in your browser, the weight in every metal, and the checks a jeweler makes. It fits, nothing pokes into your finger, nothing's too thin. |

See it work first: [a sample `/3d-maker` run](examples/3d-maker-sample.md).

## Your first 15 minutes

1. **Install it** (above). One minute.
2. **Design it.** In a new Code chat, type `/jewelry-design` and describe it: "design me an engagement
   ring with an oval diamond and a thin gold band". Add your ring size if you know it.
3. **See it on your hand.** Take a photo of the back of your hand from straight above, in daylight, and
   type `/on-my-hand`. Click both sides of your finger, and all five go on.
4. **Make it real.** Pick your favourite and type `/3d-maker` with your size. Spin it in the viewer, or
   3D print a copy to try on.
5. **Get it made.** `/fair-price` for what it should cost, then `/jeweler-order` to ask two or three
   jewelers for a quote.

## Connect Higgsfield (once)

Everything works without it. The designs, the 3D models, their pictures and the page on your hand are all
made on your computer, for free. Higgsfield makes the real-looking picture of a design on your hand
right inside Claude. Without it, you get the exact prompt to paste into ChatGPT or Gemini.

To connect it, go to [higgsfield.ai/mcp](https://higgsfield.ai/mcp) and click **Add Higgsfield to
Claude**. It opens Claude's add-connector form already filled in: click **Add**, then **Connect**,
and sign in to Higgsfield. (Or add it by hand: click **Plugins** in Claude's left sidebar, then
**Add**, then **Add custom connector**. Name it **Higgsfield**, paste `https://mcp.higgsfield.ai/mcp`
as the URL, click **Continue**, then **Add**, and sign in. On some accounts it's **Customize**, then
**Connectors**, then **+ Add**.) Test it by asking "What is my Higgsfield credit balance?" It needs a
paid Higgsfield plan, and each picture uses a few credits: the skills tell you the cost and wait for
your OK before making one.

## The fine print

**The 3D model is real, and it's a starting point.** It's built to your exact size, with every stone at
its real size, and it passes the checks a printer or a CAD program needs. A jeweler will still refine it
before making it: they cut the stone seats, join the parts and add fine details like milgrain or
engraving, which aren't in the model.

**The price is part exact, part research.** The metal's weight comes from the model, so its value at
today's price is exact. The making, the margin and the stones are a fair range from real prices found on
the day, with a link to each. Prices vary by jeweler and change every day.

**Carats from millimetres are an estimate.** Two stones the same size can weigh 5 to 10% apart, from how
deep they're cut. The certificate has the real weight.

**The pictures are previews.** The design pictures are drawn from the real 3D model, so the proportions
are true, but real metal and stones have more shine and sparkle. A real-looking picture on your hand is
made by AI from your photo: Claude checks it against the design before showing you.

**Your photos stay yours.** The page that puts the designs on your hand runs in your browser: your photo
isn't uploaded anywhere. It only goes to Higgsfield if you say yes to a real-looking picture. Use your
own photos, or a friend's who said yes.

**Nothing happens without you.** It never sends an email, buys, orders or books anything, and no credits
get spent until you say yes to the cost. The email to a jeweler opens in your own email for you to send.

**Originals only.** It designs new pieces. It won't copy a brand's signature design or put a brand's name
on one.

**Your files stay yours.** The designs, pictures, 3D files and pages are saved in the folder you're
working in. `~/.claude/jewelry-designer/` only remembers which designs you're working on.

**Not made by them.** This isn't affiliated with any jeweler, gem lab, or 3D printing service, or with
Higgsfield, OpenAI or Google.

## For power users

- **As a plugin**, inside Claude Code:
  `/plugin marketplace add maverickmaltin/jewelry-designer-skill`, then
  `/plugin install jewelry-designer@jewelry-designer-skill`. Plugin commands get a prefix:
  `/jewelry-designer:3d-maker`.
- **For one project only:** copy the `skills/` folders into that project's `.claude/skills/`.
- **No Claude Code?** Paste any single `SKILL.md` at the top of a chat and it runs as a mode. You lose
  the Python tool, and with it the 3D models, the pictures and the page on your hand.
- **Your files somewhere else:** set `JEWELRY_HOME` to a folder, and the designs you're working on are
  remembered there instead of `~/.claude/jewelry-designer/`.

The tool runs on plain Python 3.9 or newer with nothing else installed (on Windows, type `python`
instead of `python3`). It reads JPEG, HEIC and WebP photos with your computer's own image tools: built in
on a Mac and Windows, ImageMagick on Linux.

```bash
python3 skills/jewelry-design/jewelry.py size "UK N"           # a ring size in every system
python3 skills/jewelry-design/jewelry.py stone oval --carat 1.5  # a stone's size in mm (or --mm 8x6 for its carats)
python3 skills/jewelry-design/jewelry.py design designs.json   # five designs: pictures and a page
python3 skills/jewelry-design/jewelry.py use 2                 # pick one
python3 skills/jewelry-design/jewelry.py model --size "US 7"   # the STL files, the viewer and the checks
python3 skills/jewelry-design/jewelry.py hand --photo hand.jpg # the page that puts them on your hand
python3 skills/jewelry-design/jewelry.py real on-my-hand-2.jpg # the prompt for a real-looking picture
python3 skills/jewelry-design/jewelry.py price --spot 2650 --setting 450-1100 --stones 900-1500 --quote 3400
python3 skills/jewelry-design/jewelry.py order --to dana@example.com --jeweler Dana --name Sam
python3 skills/jewelry-design/jewelry.py status                # what you're working on
```

## License

MIT. Use it, change it, share it.
