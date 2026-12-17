# Making the real-looking pictures

The tool makes the designs, the 3D models and their pictures by itself, for free. A real-looking picture
of a design on the user's own hand is the one thing it hands to an image model: `/on-my-hand` saves their
photo with the design placed at its real size, and `jewelry.py real` prints the prompt and the images to
send. This is how to turn them into a picture, and how to check it.

## Whose photo

- **Their own hand, or a friend's who said yes.** If it isn't clear, ask once: "Is this your hand, or
  someone who's OK with it?"
- **Adults only.** If the person looks or says they're under 18, don't make pictures of them.
- **Never a celebrity,** or anyone who didn't say yes.
- **Clothes on** for a necklace: neck and collarbones, nothing lower.

## Photos that work

- **A ring:** the back of the hand flat on a plain table, fingers a little apart, from straight above,
  about 30 cm away, in daylight. Straight above matters: it's what makes the size true.
- **A bracelet:** the wrist from straight above, the same way.
- **A necklace:** from the front, standing straight, against a plain wall.

The tool reads JPEG, PNG, HEIC and WebP photos on a Mac and Windows (on Linux, with ImageMagick). If one
won't open, save it as a JPEG first. Get a photo's size, for the aspect ratio, with
`sips -g pixelWidth -g pixelHeight photo.jpg` on a Mac.

## With Higgsfield

Use this when the Higgsfield connector is connected (its tools include `generate_image`, `media_upload`
and `estimate_image_cost`).

1. **Pick the model.** Run `models_explore` with action `list` and type `image`, then check the one you
   pick with action `get` (its reference roles, how many images it takes, its aspect ratios). You want a
   model that edits a supplied image and keeps everything else unchanged, including people in real
   photos, and that takes a second reference image. The saved picture goes first, the design second.
2. **Price it, then ask.** Run `estimate_image_cost` for the number of pictures, then ask: **"Make
   [the picture] with Higgsfield? It costs about N credits."** Nothing is uploaded or spent until they
   say yes. If Higgsfield asks which balance to pay from, ask them that too.
3. **Upload the images.** For each image the tool listed, run `media_upload` with the filename, then
   `curl -X PUT -T photo.jpg "<upload_url>"` with the content type it gives, then `media_confirm`.
4. **Make it.** Call `generate_image` with the model, the prompt exactly as the tool printed it,
   `medias` (the images in the order printed), `count` 1, and the aspect ratio closest to their photo.
   When the job finishes (`jobs_wait`), download the picture into the folder they're working in, with
   the `SAVE AS` name: `curl -fsSL "<image url>" -o oval-halo-on-me.png`.
5. **Look at it before you show it.** The checks are in `/on-my-hand`. If it fails, say so plainly. Ask
   before spending credits on another try.

## Without Higgsfield

They make the picture in ChatGPT or Gemini themselves. Hand them plain steps:

1. Open ChatGPT (or Gemini) and start a new chat.
2. Attach these, in this order: the `IMAGES` list in plain words, with each file's name and folder ("1,
   your hand with the ring on it: on-my-hand-2.jpg in Downloads; 2, the design: 2-oval-halo.png in
   Desktop/ring").
3. Paste this and send: the `PROMPT`, exactly as printed, in a code block.
4. If the picture comes back cropped or a different shape from your photo, say "keep the exact framing
   and shape of my photo" in the same chat.
5. Save the picture as the `SAVE AS` name the tool gave, then tell me.

When it's back, check it with the checks in `/on-my-hand`. If they'd like it done right here next time,
point them to the Higgsfield part of the README.

## What to tell them about the pictures

The design pictures are made from the real 3D model, so the proportions are true. The real-looking
picture on their hand is a preview made by AI from their photo: it can shift a stone or a prong, which is
why you check it. The finished piece will have more sparkle than any picture.
