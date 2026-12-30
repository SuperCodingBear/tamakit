# Sharing with Studio

## What can leave a private workspace

| Item | Handling |
| --- | --- |
| Workshop creation | Share only after checking that you own all artwork and game rules. The .tkcreate file carries a single design. |
| New preset reference | Contains only a format, model, input SHA-256 and built-in preset name. The recipient rebuilds with the matching local input. |
| New support ZIP | Contains one summary with the version, browser flag and a fixed status category. No automatic upload. |
| Everything else | Keep private. This includes ROMs, builds, local projects, backups, caches, screenshots, machine saves, logs, older modules and old reports. These can contain game data. |

Use **Share preset** after building an unchanged supported P1/P2 project. On other models the reference button in Growth Lab identifies its named preset regardless of edits in the editor. Custom projects stay local. Save them privately. **Save pet locally** stores a machine snapshot in the native workspace or the local browser database. Use **Load pet** on the same build to resume or import a trusted older .tkpet. A new save no longer produces a portable file. Preset references do not transfer custom artwork, rules, names, packing choices or saved progress. Only open trusted older files locally. Do not assume files made before this release meet these rules.

## Workshop

Open **Workshop** without loading a ROM. Choose **Character**, **Artwork** or **Minigame**. Start with a blank grid or the editable SYNC rules. Opening a creation or switching types replaces the draft. Closing the panel keeps the draft until the page reloads. Download a copy before leaving.

1. Draw original pixels, or edit the rules. Review every pose and any game sprites. Use only work you created and have permission to share. Leave out traced or redrawn game characters, logos, game text and borrowed routines.
2. Confirm your rights and choose **Download creation**. Give the other person just that .tkcreate file. Nothing is uploaded automatically. Treat messages and attachments from unknown authors with care.
3. The recipient selects **Workshop → Open creation** and reviews it before choosing **Apply to project**. Open a local edition first to enable that button. Check the room meter, play the build and keep the output private.

**Character** carries a name of up to five characters and one to four poses. P1/P2 fills the local pose list by cycling these drawings. A new slot takes its initial behavior from adult 7. Connect it to a growth path in Evolution. An existing slot retains its behavior. When editing egg variants, select the desired egg locally first. **Artwork** replaces one selected pose. Linked halves can update other poses in that project.

On Digital Monster, either drawing type applies the displayed pose to a custom form. Start with an 8 × 8 design for the standard mask. Larger designs require enough space for the expanded artwork.

**Minigame** uses the bounded scene language. In SYNC, the two markers slide in opposite directions. Press A to step left and B when they align. Each successful lock scores and moves the pin. A miss resets the streak. Try to reach nine. C exits. Change the title and rules to make your own. The Workshop accepts up to four counters, eight draw commands and 64 actions. Only used 8 × 8 sprites can be overridden. Each recipient’s compiler supplies the engine and drawing routines. A Digital Monster install can replace an existing custom arcade after confirmation. The stock activities remain local.

### What the check does

A .tkcreate is a single canonical ASCII JSON document up to 8 KiB. The reader rejects extra fields, duplicate keys, alternate encodings and trailing data. It accepts a strictly defined drawing or scene and regenerates it for comparison. Export renames counters and has no field for comments, paths, saves, ROM words, raw code, settings tables, evolution records or attachments. It has no access to the open project. The Workshop does not extract designs from a mixed project or convert old mods automatically. For existing original scenes, paste the scene object without its about field and check all artwork.

The offline filter checks 8 × 8 details against an exclusion list of fingerprints. The package stores digests without pixels or coordinates. Reflections, rotations, inverted colors and single-pixel changes are checked. Sparse marks and other transformations may go undetected. Independent work can match by chance. Review authorship and permission before sharing.
