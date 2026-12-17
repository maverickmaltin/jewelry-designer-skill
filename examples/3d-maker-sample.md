# A sample /3d-maker run

A real run of the tool from one sentence: five versions of an engagement ring, then the first one made
into a real 3D model at US size 6. The pictures are the tool's own, unedited.

![Five versions of the ring, then design 1 in the 3D viewer with its checks](3d-maker-sample.jpg)

## What they asked

> Design me an engagement ring with an oval diamond and a thin gold band.

## The five versions

`/jewelry-design` asked nothing, and said what it picked: a 1 carat oval diamond, 14k yellow gold, and a
1.8 mm band, at US 6.5 until they gave their size. Then it wrote five versions and ran `design` on them:

| | Design | What's different | Metal |
| --- | --- | --- | --- |
| 1 | Classic oval solitaire | Four slim prongs and a thin band: nothing takes attention from the stone | 2.09 g |
| 2 | Oval halo | 24 diamonds of 1 mm round the oval, so it looks bigger | 2.38 g |
| 3 | East-west bezel | The oval turned sideways in a smooth gold rim: nothing to snag | 2.58 g |
| 4 | Oval and pears | Two 0.2 carat pear diamonds, 5.1 x 3.3 mm, hug the oval | 2.33 g |
| 5 | Six prongs and pave | Six prongs, and 14 diamonds of 1.3 mm along the top of the band | 2.34 g |

Every one has the same centre stone: a 1 carat oval diamond is 8 x 5.7 mm. They picked the first, and
said they're a US 6.

## What the tool printed

`model --size "US 6"`, after `use 1`:

```
DESIGN          Classic oval solitaire (design 1)
CLOSED          every part is a closed solid (7 parts, 8448 triangles)
FITS            US 6 · UK L½ · EU 52 · 16.51 mm across the inside, measured on the model
FINGER          nothing pokes into the finger
HEIGHT          the top is 5.5 mm above the finger
THICKNESS       band 1.6 mm, band width 1.8 mm, prongs 1.03 mm
WEIGHT          2.05 g in 14k yellow gold
IN OTHER METALS 18k gold 2.44 g, platinum 3.28 g, sterling silver 1.62 g
STONES          Centre stone: 1 ct oval diamond, 8 x 5.7 mm
TOTAL CARATS    1 ct (estimated from the sizes)
NOTE            The parts overlap as separate closed solids: a 3D printer's slicer joins them by itself, and a jeweler's CAD program joins them with one click (a boolean union).
NOTE            The stones sit in their settings, but the seats they need aren't cut into the metal: the jeweler cuts those when setting them.
FILE            classic-oval-solitaire-print.stl  (the whole piece, to 3D print or send to a jeweler)
FILE            classic-oval-solitaire-metal.stl  (only the metal)
FILE            classic-oval-solitaire-stones.stl  (only the stones, at their exact sizes)
PICTURES        classic-oval-solitaire-product.png, classic-oval-solitaire-top.png, classic-oval-solitaire-front.png, classic-oval-solitaire-side.png
3D VIEWER       classic-oval-solitaire-3d.html
```

The STL files check out on their own too: every edge of every part is shared by exactly two triangles,
so they're closed solids a printer can slice. The inside of the ring measures 16.51 mm across, a US 6,
and the whole ring is 19.7 mm across the outside and 23.6 mm tall. The stone is 8 x 5.7 mm and 3.3 mm
deep.

## What Claude told them

Here's your ring as a real 3D model, at exactly a US 6. It passes the checks a jeweler makes: the inside
is your size, nothing pokes into your finger, and the thinnest metal is the prongs at about 1 mm, which
is normal for a 1 carat stone. It's 2.05 g of 14k gold. The same ring would be 2.44 g in 18k gold or
3.28 g in platinum, so the metal is a big part of why platinum costs more.

Three files: `classic-oval-solitaire-print.stl` is the one to 3D print or send to a jeweler. The viewer
page lets you spin it and hide the stone to see the setting.

To try it on first: print the `-print.stl` at 100%, in millimetres. A resin printer gets the prongs
crisp; a filament printer is fine for the size and feel. If you don't have a printer, I can find a few
print services or makerspaces near you and compare their prices for this file.

Next: `/fair-price` for what it should cost (it works out what the gold in it is worth at today's price,
then adds the making, the margin and the diamond from real prices), then `/jeweler-order` to send it to
two or three jewelers for a quote. A jeweler will still refine the model: they cut the stone's seat and finish it,
and a polished ring comes out a hair different from the file.
