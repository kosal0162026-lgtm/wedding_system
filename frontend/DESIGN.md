# Admin design system

Applies to the Super Admin screens only. Invitation templates get their own palettes and type; those are not decided yet (plan, Sections 17.4 and 17.5).

The admin is a work tool used by one person to enter many weddings. It should be calm, legible and quick to scan, so the colour is spent in one place: the teal primary on actions and focus.

## Colour

All colours are CSS variables in `src/app/globals.css`, mapped to Tailwind names in `tailwind.config.ts`.

| Name | Hex | Use |
|---|---|---|
| ink | `#1F2536` | Body text |
| muted | `#5B6475` | Help text, secondary text |
| paper | `#F6F7F9` | Page background |
| surface | `#FFFFFF` | Forms, tables, panels |
| line | `#DDE1E8` | Borders and dividers |
| primary | `#0F6B6E` | Main buttons, focus ring (hover `#0B5558`, soft `#E3F1F1`) |
| gold | `#7A5614` on `#F6EACB` | Pro plan badge only |
| danger | `#B3261E` on `#FBE9E7` | Errors, archived |
| success | `#1B6B43` on `#E2F3EA` | Published |
| neutral | `#3C4456` on `#E9ECF1` | Draft |

Light theme only. Status is always shown as a word, never by colour alone.

## Type

One family, Kantumruy Pro, loaded with `next/font` for Khmer and Latin. It keeps mixed Khmer and English text at the same weight and rhythm. Body text is 16px so iOS does not zoom into fields. Khmer text (`:lang(km)`) gets a taller line height.

## Layout and behaviour

- Left-aligned, single column on mobile, narrow measure for forms.
- Controls are at least 40px tall.
- Visible keyboard focus everywhere. Reduced motion is respected. No decorative motion.
- Components live in `src/components/ui`: `Button`, `TextField`, `StatusBadge`, `PlanBadge`. Add a component only when a second screen needs it.

## Writing

Sentence case, plain verbs, and one name per action ("Publish" gives "Published"). Errors say what went wrong and how to fix it. The backend's messages are shown as they are.
