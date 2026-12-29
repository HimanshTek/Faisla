# Design

A housing society's meeting, and the office that keeps its record: plastic chairs on the parking floor, a register bound in quilted red cloth, pink slips pegged on a string, a rubber stamp, a blue inland letter. Everything on screen comes from there.

## The register

The app is one object: a bahi-khata, the red quilted ledger an Indian shop keeps.

- **The spine** is quilted cloth and stays where it is. It holds the way back, the name on a pasted label, the index and the language.
- **The page** beside it is paper, and it turns. Going to a later part turns the leaf over the spine, going back turns it back. The first page opens like a cover.
- **The margin** is a red double line, and everything hangs off it. Stamps, dates and counts sit to its left, words to its right, on every page.
- **One part at a time.** Promises, meetings, asking, people and recording are leaves of the book, not sections of a long scroll.
- **Recording** is the one page made of cloth, with one big key. What you are asked about a recording appears once there is one.

On a phone the spine lies along the top and the index along the bottom, under the thumb, with the record key in the middle.

The cloth and the paper are our own pictures, drawn by a script, in `static/cloth/`: 41 KB for all three. The words never sit on the quilting, only on plain cloth or paper.

## The front page

It opens on the whole idea at once, and you can try it with your own voice. A register lies on red cloth. The decision in it is in a language you don't read, everyone else has said yes, and you are asked to agree. If you do, the wooden stamp comes down, stops short of the paper, shakes its head and goes back. Pick your language and the whole page turns into it, the question is read out, and your answer is drawn as ink. Then the stamp falls.

- One bright thing: the stamp. It is our own model, drawn once with its two shadows (`static/sign/`), so it can lift off the paper without any 3D code on the page. Everything around it is quiet.
- It starts in Odia, or in Malayalam for someone whose browser is set to Odia, so that most people can't read it.
- A visitor's sound is measured in the browser and goes nowhere. Without a microphone the line is drawn anyway, and says so.
- The drawings under "why" are counts, not decoration: eleven struck-out names, thirteen shut books, 81 dots of 100. The names are drawn, not copied from anyone.
- Then the register with everyone's answers, a letter, the real recordings, and last an empty chair in the room where the meeting happened. That picture is ours too: `static/room.js` seen from three cameras, wide, mirrored for Urdu, and tall for phones, kept in `static/scene/`.
- Each band is one material: cloth, turmeric, ruled paper, letter blue, cloth again. The last thing on the page is the name, cut from the quilt.
- Each drawing draws itself once, when you reach it: the names are struck out one by one, the books shut, the dots fill, the letter unfolds.
- One gold button on a screen. Everything else is quieter.

Files: `static/sign.js` is the first screen, `static/home.js` the rest.

## A voice as a signature

`stroke()` in `static/lib.js` draws it. The loudness of the voice is measured every 40 milliseconds, silence at both ends is cut, and at most 72 steps are kept. The pen goes up for one step and down for the next, further for a louder one, and leans like handwriting. Each person has one colour of ink, and it is the same wherever their words appear.

A yes is drawn in pencil, thin and grey, until the person has said what it was for. Then the same line is drawn in their ink, so an organiser can see at a glance which yeses don't count yet. A no is in ink at once.

Someone who tapped a button has a name and an answer over an empty line. Someone who hasn't answered has a dotted one. So a page of signatures shows at a glance who was heard. While you listen, the line writes itself again for as long as the voice lasts.

## One meaning per material

| Material | Means | Colour |
|---|---|---|
| Quilted red cloth | The spine of the register: where you are and where you can go | `--cloth` #a3152b |
| White page, red margin | The record: what was said and decided | `--paper` #fcfcf8 |
| Pink slip on a string | A promise: one person's job | `--slip` #f8c1cc |
| Blue inland letter | A letter to one person | `--letter` #b9dcf4 |
| Green chalkboard | One person's news for everyone | `--dado` #1c5a4e |
| Turmeric | The one main button, and anything waiting for you | `--haldi` #f9b81c |
| Ink blue | Words and controls | `--ink` #1c2b80 |
| Round ink-blue key | Press it and you hear something. It turns marigold while it plays | `--ink` |
| Line of ink over a name | What that person answered, in their own voice | One ink for each person |
| Cassette in an ink-blue deck | What is playing now, and the buttons that move it | `--ink` |
| Ruled notebook page | What Raman caught in the story, and what went past | `--paper` |
| Blue enamel name plate | A flat in the example society: go in as that person | `--ink` |
| Index tabs | One part of the register, or one real recording | `--paper` on `--cloth-deep` |

A material is never used only to decorate. If something is pink, someone has to do it.

## The logo

फ with a marigold diamond beneath it. In Hindi, that dot (the nukta) is the only difference between फ and फ़, the sound that starts फ़ैसला, "decision". The small mark that changes the meaning is the whole idea of the app. The name beside it is written in the reader's own script. File: `static/icon.svg`.

## The proof is on show

A decision is only worth something with the words behind it, so they are never hidden behind a label. Beside the round key you read the line that settled it, in the pen colour of the person who said it. Open it for the whole exchange. This is `said()` and `evidence()` in `static/lib.js`, and it looks the same on the record, on a slip and in a letter.

## The woven border

The one showpiece. It is made from the meeting itself, by `cloth()` in `static/lib.js`:

- Each diamond is a stretch of talking, wider for longer, in the colour of the person who spoke.
- Below it, the row of temple shapes shows the matters: whole for agreed, split and white for disputed, outline only for open.
- Tap one to hear it.

It runs along the top of the meeting's page, with the small stamps hanging from it. Every meeting makes its own cloth. While a meeting is being worked out, its cloth is still on the loom.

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

The same few things, in the same places on every page. They live in `static/nav.js`.

- **The way back** is at the top of the spine. It says where it goes: "Back to Shanti Heights", "Leave the example", "Home". If you came from there, it takes you to the same spot on that page, not to the top.
- **The index** lists the parts of this register or letter, and how many things wait in each. It has a link for every part, so a page can be opened at the right leaf.
- **The menu** lists everything Faisla has, and your own registers and letters. On the front page the main places are in the bar instead.
- **Pages do not start over.** A link fetches what the next page needs while a running stitch crosses the top, then the leaf turns. The browser's own back and forward buttons do the same. Older browsers load the page as before.
- **A cross** in the corner of every box. Escape and a tap outside close it too, but a stray tap does not throw away something you have typed.

Looking at the example as someone else is a step sideways, so leaving takes one tap however many people you looked in on. In the story, "Leave" stays in the same corner from the first screen to the last. Names typed for a new group are kept while you look at another page.

## Stamps

Each stamp carries its word, not just a colour. Agreed is only an outline, with "in the meeting" under it, until every member has said yes for themselves. Then it is inked in full. Left open has a dashed edge. If a matter is open because somebody said they did not understand it, how many people that was stands under the stamp. The small stamps show a tick, a cross and a question mark. The word is in the reader's language with the English beneath, so two people can compare pages.

The ward meeting on the front page stands on the lime-washed wall of the hall from the story, down to its green skirting. What was said is on one side, what became of it on the other. Words nobody could make out are drawn as a scribble, never guessed at.

## Type

- **Anek** for almost everything. One family, drawn for nine Indian scripts and Latin, so no language gets a lesser page.
- Headlines, dates and counts use its narrow cut at its heaviest, like a ticket or a painted board. The same cut exists in all ten scripts, so a Tamil headline is as loud as an English one.
- **Yatra One** only where a sign painter would have been: the enamel plates and the boards in the room.
- **Noto Nastaliq Urdu** for Urdu, with taller lines.
- Seven sizes for all text (`--t-xs` to `--t-3xl` in `static/style.css`). Only headlines grow with the screen.

## Rules

- The logo, the headings and the text share one left edge, on every page (`--page`, `--gutter`).
- Links are quiet and appear once. A row of people has one link each, and a pencil to change them.
- Things you rarely need are folded, with our own arrow, never the browser's triangle.
- Works at 375 px wide first. Buttons are at least 44 px tall.
- No verdict is told by colour alone.
- Buttons say what happens, in one to three words. No jargon, no "AI" as a selling point.
- Movement answers a tap or shows something arriving: a leaf turning, a stamp landing, a letter unfolding, slips settling on their string. Each happens once, and none of it when the phone asks for less motion.
- Speak to the reader as to an elder: आप, நீங்கள், మీరు.
- Text must survive being twice as long. Tamil and Malayalam are the test.

## Left out on purpose

Checked by hand against the [Impeccable slop list](https://impeccable.style/slop/) and the [unslop](https://github.com/heydamir/unslop) skill's checklist: no gradient text, purple glow, glass cards, identical card grids, small capitals above headings, side stripes, emoji as icons, or big-number heroes. The big red figures in the margin are counts of what is on that page, where a register has them. Also no mandalas, paisley corners, elephants or flag colours: Indian comes from the objects people use at a meeting, not from ornament.
