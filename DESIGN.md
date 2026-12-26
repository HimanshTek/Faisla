# Design

A housing society's meeting, and the office that keeps its record: plastic chairs on the parking floor, a limewashed wall, a register bound in red cloth, pink slips on a thread, a rubber stamp, a blue inland letter. Everything on screen comes from there.

## The front page

It opens in the room where the meeting is happening. Three neighbours are talking at once in three languages, and the register rises from the floor of that room with what they decided. That one scene explains the problem and the answer before anyone reads a paragraph.

- The picture is our own: `static/room.js` rendered from three cameras, wide, mirrored for Urdu, and tall for phones. Each camera looks straight at the group, so nobody is stretched by a wide lens. It lives in `static/scene/`.
- The words over people's heads are real text, so they stay sharp. On a phone two fit, so the third is left out.
- After it, each section sits on a different material: white record, red cloth for the real recordings, blue letter, the woven border across the full width, pink slips, enamel plates. No two neighbours look alike.
- One gold button on a screen. Everything else is quieter.

## One meaning per material

| Material | Means | Colour |
|---|---|---|
| Red cloth with small flowers | The cover of the register: where you are | `--cloth` #a3192e |
| White page | The record: what was said and decided | `--paper` #fdfefc |
| Pink slip on a thread | A promise: one person's job | `--slip` #fbdde0 |
| Blue inland letter | A letter to one person | `--letter` #c2dcf0 |
| Green chalkboard | One person's news for everyone | `--dado` #1c5a4e |
| Marigold | Belongs to the cloth: border, main button on the cover | `--haldi` #f6b91f |
| Ink blue | Words and controls | `--ink` #1f2a6d |
| Limewash green | The wall behind it all | `--wall` #e1ece5 |
| Round ink-blue key | Press it and you hear something. It turns marigold while it plays | `--ink` |
| Cassette in an ink-blue deck | What is playing now, and the buttons that move it | `--ink` |
| Ruled notebook page | What Raman caught in the story, and what went past | `--paper` |
| Blue enamel name plate | A flat in the example society: go in as that person | `--ink` |
| Index tabs | One real recording each | `--paper` on `--cloth-2` |

A material is never used only to decorate. If something is pink, someone has to do it.

## The logo

फ with a marigold diamond beneath it. In Hindi, that dot (the nukta) is the only difference between फ and फ़, the sound that starts फ़ैसला, "decision". The small mark that changes the meaning is the whole idea of the app. The name beside it is written in the reader's own script. File: `static/icon.svg`.

## The proof is on show

A decision is only worth something with the words behind it, so they are never hidden behind a label. Beside the round key you read the line that settled it, in the pen colour of the person who said it. Open it for the whole exchange. This is `said()` and `evidence()` in `static/lib.js`, and it looks the same on the record, on a slip and in a letter.

## The woven border

The one showpiece. It is made from the meeting itself, by `cloth()` in `static/lib.js`:

- Each diamond is a stretch of talking, wider for longer, in the colour of the person who spoke.
- Below it, the row of temple shapes shows the matters: whole for agreed, split and white for disputed, outline only for open.
- Tap one to hear it. On the front page it weaves itself while the example plays.

It runs the full width of the page under the meeting's title, with the small stamps hanging from it. Every meeting makes its own cloth.

## The tape deck

Every recording plays in one deck at the bottom of the screen, so the buttons are always in the same place: back and forward ten seconds, hold, four speeds, and the next decision when there is one. The two reels turn while it plays, and the tape moves from the left one to the right one, so you can see how far along you are. The yellow marker on the words keeps time at any speed. The speed you pick is remembered on that phone.

## The room

`/story` puts you in a chair at the example meeting. The idea is to feel the problem before seeing the answer: half of what is said goes past you, everyone turns to you, and you have to say something.

- Your answers matter. Two questions, six endings, each a recording that Faisla processed. The register shows what your words did to it.
- The choices sit beside the room on a wide screen and below it on a phone, never over the people who are waiting for you.
- The notebook at the side fills as people talk. What you understood is written out. What you did not is a scribble, until you ask what it means.
- Nobody is held there: skip a line, skip to your turn, skip to the end, or leave.

- You see it from Raman's wheelchair, at Raman's eye height, holding a steel tumbler of tea.
- The lines you cannot understand are greyed and stay in their own script. On the replay the meaning is marked in yellow, the same marker that shows proof everywhere else.
- Each speaker wears the colour of their thread in the woven border, which weaves itself along the bottom as they talk.
- The afternoon turns to dusk as the meeting goes on. The room has only what a real parking floor has: a lift with its notice, electricity meters, plastic chairs, scooters, a sleeping dog.
- Few polygons and flat colours, so a phone can draw it. If frames come slowly, the picture gets softer instead of jerky.
- With less motion asked for, the camera does not sway or swoop. Without WebGL2 the lines are shown on a plain wall.

Files: `static/paper.js` draws, `static/room.js` holds the room and people, `static/story.js` tells it.

## Getting around

Four things, in the same places on every page. They live in `static/nav.js`.

- **The bar:** the name (home), the language, and the menu. The menu lists everything Faisla has, and your own registers and letters. On a wide screen, pages for newcomers list the main places in the bar instead.
- **One way back,** at the start of the line under the name. It says where it goes: "Back to Shanti Heights", "Leave the example", "Home". If you came from there, it takes you to the same spot on that page, not to the top.
- **The parts of a long page,** in a strip that stays at the top while you read: promises, meetings, people and so on. Tap one and its heading is marked for a moment.
- **A cross** in the corner of every box. Escape and a tap outside close it too, but a stray tap no longer throws away something you have typed.

Looking at the example as someone else is a step sideways, so leaving takes one tap however many people you looked in on. In the story, "Leave" stays in the same corner from the first screen to the last. Names typed for a new group are kept while you look at another page.

## Stamps

Each stamp carries its word, not just a colour. Left open has a dashed edge, and the small stamps show a tick, a cross and a question mark. The word is in the reader's language with the English beneath, so two people can compare pages.

## Type

- **Eczar** for headings, dates and names: a sturdy printed face drawn for Devanagari and Latin together. It keeps the feel of a printed register and stays clear at small sizes, where the heavier face we had before filled in.
- **Noto Serif** for headings in Kannada, Tamil, Telugu, Malayalam, Bengali, Gujarati, Punjabi and Odia, so every language gets a printed heading, not only Hindi and English.
- **Yatra One** only where a sign painter would have been: the enamel plates and the boards in the room.
- **Anek** for everything else. One family drawn for nine Indian scripts and Latin, so no language looks like an afterthought.
- **Noto Nastaliq Urdu** for Urdu, with taller lines.
- Seven sizes for all text (`--t-xs` to `--t-3xl` in `static/style.css`). Only headlines grow with the screen.

## Rules

- The logo, the headings and the text share one left edge, on every page (`--page`, `--gutter`).
- Links are quiet and appear once. A row of people has one link each, and a pencil to change them.
- Things you rarely need are folded, with our own arrow, never the browser's triangle.
- Works at 375 px wide first. Buttons are at least 44 px tall.
- No verdict is told by colour alone.
- Buttons say what happens, in one to three words. No jargon, no "AI" as a selling point.
- Movement only answers a tap or shows a stamp landing, and stops when the phone asks for less motion.
- Speak to the reader as to an elder: आप, நீங்கள், మీరు.
- Text must survive being twice as long. Tamil and Malayalam are the test.

## Left out on purpose

Checked by hand against the [Impeccable slop list](https://impeccable.style/slop/) and the [unslop](https://github.com/heydamir/unslop) skill's checklist: no gradient text, purple glow, glass cards, identical card grids, small capitals above headings, side stripes, emoji as icons, or big-number heroes. Also no mandalas, paisley corners, elephants or flag colours: Indian comes from the objects people use at a meeting, not from ornament.
