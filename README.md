# Faisla

**The meeting ended. Did everyone hear the same thing?**

Faisla (फ़ैसला, "decision") is for housing societies, self-help groups, parents' meetings and unions: groups where people speak different languages, talk over each other, and remember different things afterwards. It records the meeting, stamps each decision with proof you can play, and tells each person in their own language.

**Try it now: [faisla.onrender.com](https://faisla.onrender.com)**, no login needed. It runs on a free server that sleeps when nobody is using it, so the first page can take about a minute. Groups made there disappear when it sleeps.

![Three decisions from the example meeting, stamped Agreed, Disputed and Left open, each with a button that plays the moment it was said](docs/stamps.jpg)

*From the example society. The people are invented and their voices are AI. The stamps, words and clips are what Faisla really produced.*

## Why it's needed now

- **People are fighting over the record.** In July 2026 the Bombay High Court [upheld the disqualification](https://www.livelaw.in/high-court/bombay-high-court/bombay-high-court-disqualification-cooperative-housing-society-managing-committee-members-539914) of a housing society's committee members, who had held back the minutes of 13 meetings. In September 2025 a panchayat head in Himachal Pradesh [was suspended](https://www.tribuneindia.com/news/himachal/panchayat-pradhan-suspended-for-forging-gram-sabha-records) after an inquiry found forged signatures in the gram sabha register.
- **Minutes in one language leave people out.** In the 2011 census, the last one with results, only about [26% of Indians](https://www.insightsonindia.com/2025/03/03/multilingualism-in-india-2/) spoke a second language. If you can't read the minutes, you can't say they're wrong.
- **People move, and the language changes.** In a [2026 survey](https://india.unfpa.org/en/news/launch-south-india-interstate-migration-survey-2entity26) of 1,824 workers from other states in Karnataka, Kerala and Tamil Nadu, 81.3% reported communication barriers, and 56.9% planned to stay where they were working. The society, union or parents' group they join there meets in a language that may not be theirs.
- **It touches a lot of meetings.** The government counts [10.08 crore women in 92.30 lakh self-help groups](https://pib.gov.in/PressReleasePage.aspx?PRID=2297764), and names low literacy as one of the things that hold them back.
- **The government has seen the need too.** Its AI tool SabhaSaar turns recordings of village meetings into minutes, and [1.36 lakh panchayats](https://pib.gov.in/PressReleasePage.aspx?PRID=2298159) had used it by August 2026. Panchayat officials check and accept those minutes. Faisla is for the members: the person who missed the meeting, can't read the page, is new to the language, or was talked over.

## What it does

Put a phone in the middle of the room and record. Then:

1. **It separates decisions from arguments.** Every matter is stamped *agreed*, *disputed* or *left open*. "Two people objected" never turns into "it was decided".
2. **Every decision comes with proof.** Tap it to hear the moment it was said.
3. **Each person gets their own voice note**, in their own language: what they agreed to do, what affects them, what is still unsettled.
4. **The whole meeting in a few sentences**, at the top of its page, in any of the 16 languages, ready to send on WhatsApp. If the record is corrected, the old summary disappears, and a new one is written with the new letters.
5. **People can answer by voice.** "It's done", "I can't do this", "I never agreed to that". The answer is attached to the decision for the organiser to see.
6. **Changes are shown.** If the organiser corrects the record after the letters have gone out, each member's page shows what it said before, crossed out, with the date.
7. **Every page is in the reader's language.** Buttons, dates, stamps, decisions and jobs, in 16 languages, and right to left in Urdu. A member's link opens in that member's language, and anyone can switch at the top of the page.
8. **Promises carry over.** The next meeting opens with what is still not done. If someone says "the pump is fixed", that promise is ticked off, with the clip.
9. **Ask the record.** "What did we decide about parking?", spoken or typed in any language. The answer is the decision itself, with its stamp and its clip, never a sentence made up by a model.
10. **Tell everyone something.** One person speaks for up to 30 seconds. Each member hears it in their own language, in that person's own voice where that is possible.
11. **Talk it over.** Press a button under your letter and ask about the meeting out loud. A Sarvam Voice Agent answers from the record. This needs one set-up step, in [VOICE_AGENT.md](VOICE_AGENT.md), and stays hidden until then.

![The four members' letters side by side, in Hindi, Kannada, English and Tamil](docs/letters.jpg)

Anything you can hear, you can pause, skip through ten seconds at a time, slow down or play at up to twice the speed. In a whole meeting you can jump from one decision to the next.

Written minutes already exist. Faisla is about what happens after them: whether everyone knows, whether they agree that is what happened, and whether it gets done.

## Try it

You need Python 3.12 or newer (built and tested on 3.13) and [ffmpeg](https://ffmpeg.org/download.html).

```
pip install -r requirements.txt
cp .env.example .env        # then paste your Sarvam API key into .env
python -m uvicorn app.main:app --port 8000
```

Open http://localhost:8000. Without a key you can still look around the example society, and nothing below needs a login.

**Hear a real conversation.** The front page has three short pieces of real talk, in Hindi and Tamil, each with the stamp Faisla gave it. See [Tried on real people](#tried-on-real-people).

**Sit in on a meeting** (`/story`, two to three minutes, sound on). You are Raman, who speaks English and Tamil, sitting in a circle of neighbours who are deciding about the lift in three languages. Twice they turn to you, and you choose what to say: agree, ask what you are agreeing to, say you cannot agree yet, or say nothing. Your answers change the meeting. There are six ways it can end, and each one is a recording of its own that Faisla really processed, with its own stamps, jobs and letter. A notebook at the side shows what you caught and what went past you. It is drawn in the browser with WebGL2 and no 3D library. A browser without WebGL2 gets the same story with the spoken lines only.

**Walk into the example society.** Open it as Meena, who runs the group, or as any member, and switch between them at the top of the page.

**Fill the example with real output.** Until you run this, the example is a hand-written sketch without audio, and the page says so.

```
python -m app.example
```

It voices a scripted meeting in Hindi, Kannada and English, with one interruption, puts the audio through the same steps as any upload, and prints what came out next to what should have. The result is saved in `sample/`.

Then make the story's other endings from that recording:

```
python -m app.choices
```

**Microphones need HTTPS.** Recording in the browser works on `localhost` and on a deployed `https://` site, not on `http://192.168…`.

## What each Sarvam product does

| Product | Job in Faisla | Code |
|---|---|---|
| **Saaras v4** (batch) | Writes down the whole meeting with mixed languages, and separates the voices | [`start_meeting`](app/sarvam.py) |
| **Dictate** | Hears a spoken answer, knowing the names and the situation. Also fills in the member list when the organiser simply says who is in the group | [`dictate`](app/sarvam.py) |
| **Sarvam 105B** | Finds decisions and jobs, writes each letter and summary directly in the reader's language, translates the record | [`_analyse`, `write_brief`, `write_summary`, `translate_many`](app/pipeline.py) |
| **Token Factory** (GLM 5.3 Flash) | Reads the same meeting separately, as a second opinion. The two models miss different things | [`_readings`, `_agreed_on`](app/pipeline.py) |
| **Token Factory** (EmbeddingGemma 2) | Finds the decisions nearest in meaning to a question, across languages, and matters that were listed twice | [`ask_record`, `_once_each`](app/pipeline.py), [`embed`](app/sarvam.py) |
| **Sarvam Prism** | Gives the verdicts: agreed, disputed or open? Did they really say yes? Whose voice is this? Is this decision what they asked about? Does this finished letter say what the record says? | [`_check_point`, `_check_promise`, `_suggest`, `says_the_same`](app/pipeline.py) |
| **Content Studio** (Dubbing) | Turns one person's message into the other members' languages, in the same voice | [`start_dub`](app/sarvam.py), [`_message`](app/pipeline.py) |
| **Voice Agents** (optional, see [VOICE_AGENT.md](VOICE_AGENT.md)) | Talks a member through their letter, live. The key stays on the server | [`talk_address`](app/sarvam.py), [`talk.js`](static/talk.js) |
| **Mayura / Sarvam Translate** | Brings answers and typed words into English, and steps in when 105B leaves something out | [`translate`](app/sarvam.py) |
| **Bulbul** | Speaks each letter, and the opening of the next meeting | [`speak`](app/sarvam.py) |
| **Document AI** | Reads a photo of the old minutes book, so unfinished jobs join the list | [`read_document`](app/sarvam.py) |

Spoken letters: Hindi, English, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu. Written letters and every page also in Assamese, Konkani, Maithili, Nepali and Urdu.

## How it avoids putting words in people's mouths

- **The model never writes a quote or a time.** It can only point to line numbers in the transcript. Quotes and clips are cut from those real lines, and numbers it was not shown are thrown away.
- **The model that finds a decision does not judge it.** Prism separately reads the lines around it and gives a probability. Below 70%, the organiser is asked to listen.
- **A "Disputed" stamp must play the dispute.** Prism points at the line where someone objects most clearly, and the clip is stretched to include it.
- **Talk is not a decision.** Prism also asks what each thing was: a matter the group had to settle, or a story, an opinion, a joke. Only the first kind goes on the record.
- **Names are not fed to the listener.** Saaras can take a list of words to expect. Given the members' names, it wrote them into real recordings where nobody had said them, so Faisla does not send them.
- **Two different models read every meeting,** twice each. What both found goes on the record. What only one found has to pass a stricter check, and a decision found that way is marked for the organiser.
- **A matter that comes up twice is listed once,** but only if the two entries mean nearly the same, Prism calls them one matter, and both have the same stamp. A dispute is never folded into an agreement.
- **A voice gets a name only when two questions agree:** "whose voice is this?" and "which voice is Meena?". Otherwise it is left blank and the organiser listens and chooses.
- **A message in another language is checked before anyone hears it.** If the copied voice does not say the same thing, it is thrown away, and a plain translation is read out in an ordinary AI voice instead.
- **Every letter is read back before it is sent.** Prism checks what it claims about each matter and job, that no job was invented, that nothing decided is told as already done, and that it greets the right person. A letter that fails is written again, and after three tries a plain one built from the record goes out instead.
- **A summary is held to the same record,** with two more checks: every person with a job is named with the right job, and nothing is in it that the record does not say.
- **Letters are respectful.** One that uses the "you" meant for a child (तू, நீ, నువ్వు) is thrown away.
- **Amounts are checked in code.** A number in a decision that nobody said is flagged. A letter with a number that is not in the record is thrown away.
- **"They asked me" is not "I agreed".** A job without a clear yes is shown that way to everyone.
- **A person checks before anyone else sees it.** The organiser confirms the voices and the record first.
- **A record that has gone out isn't changed quietly.** Once the letters are written, members see the old wording of any decision that is changed or removed. Someone whose job is changed, moved or removed sees that too, and a line whose speaker is renamed says so ([`changes.py`](app/changes.py)). Corrections made before the first letters are not shown.
- **An answer never edits a decision.** It sits beside it. An unclear answer is not guessed at: the person picks what they meant.

## Privacy

- Uploading requires confirming that everyone knew they were being recorded.
- Nobody needs an account. Each person has a private link, and the organiser has a separate one. **Anyone who has a link can use it**, so treat links like keys.
- A login is optional. It only keeps your links together, so that you can find them on another phone. It is a name and a password, with no email or phone number, so a forgotten password cannot be reset (the links still work). Passwords are stored as scrypt hashes. After 8 wrong tries, that name has to wait 15 minutes. Deleting the login deletes the list and nothing else.
- Members hear only the moments behind a decision. They cannot play the whole recording.
- Recordings of spoken answers and questions are deleted once they are written down.
- A message for everyone uses the speaker's own voice, so the speaker has to tick a box first. Members are told it was made with AI and can play the original. Deleting the message, or that person, deletes all of it from this server.
- Deleting a meeting or group removes its recording, clips, notes and translations from this server. If the letters had gone out, members still see that a meeting on that date was deleted, but nothing that was in it. A single decision that is removed stays on their pages, crossed out, until the meeting is deleted. Audio and text are sent to Sarvam for processing, under Sarvam's terms.
- In a live talk, the voice agent is told the person's name, the group's name and what their page already shows. It is not told the organiser's notes about them. The sound goes from their browser to Sarvam.
- Faisla never messages anyone. It writes the reminder, and the organiser sends it.

## Tried on real people

The example's voices are AI, so Faisla was also run on [Indic DiarBench](https://huggingface.co/datasets/sarvamai/indic-diarbench), Sarvam's own set of real conversations in Indian languages with transcripts checked by people ([Mehendale et al.](https://arxiv.org/abs/2607.23808), Interspeech 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).

Three short pieces, 84 seconds in all, are in `sample/` (`real-0.mp3` to `real-2.mp3`) and play on the front page. They are cut from recordings `hindi_076` and `tamil_058`, with the volume evened out. The words shown are Faisla's own transcript, with a few very short or repeated lines left out, and the names in the Hindi ones are invented. The front page also says what Faisla got wrong in them.

**From sound to letters:** two recordings, 15 minutes and three people each. One is friends planning an evening in Hindi. The other is colleagues talking in Tamil, with the microphones away from the speakers.

| | Hindi | Tamil |
|---|---|---|
| Speech credited to the right person, while one person talks | 96% | 98% |
| Time from upload to letters, without the organiser's checks (longer when Sarvam is busy) | 99 seconds | 66 seconds |

What each record should contain was written down first, from the human transcripts. Everything on both lists was found. In the Hindi one, the jobs about who pays for petrol went to the wrong person (see the misheard word below), and a trip nobody had settled was stamped agreed, but marked for checking. Faisla could not be sure from the talk who was who, so it left all six voices blank for the organiser to name.

**Deciding what counts:** the first version put ghost stories on the record as "agreed". After the fixes, both versions were run on four recordings that had never been used before: film and TV talk and a debate, where a group has almost nothing to decide. These used the transcripts, not the sound.

| Found in 74 minutes of such talk | First version | Now |
|---|---|---|
| Matters put on the record | 42 | 2 |
| Jobs given to someone | 5 | 0 |

The two that are left are small things the speakers did say: taking a break, and what to call the topic.

On a real staff meeting from the same set, in Marathi, all 11 matters it recorded had been discussed. One of its four jobs went to the wrong person.

## Limits

- **It has not been used by a real group yet.** It has been tried on real recordings of people talking (see above), but those were relaxed conversations, each in one language mixed with English.
- **One misheard word can change a job.** In a real recording someone said they would *not* pay for the petrol, and Saaras heard that they would. The clip is there so the organiser can catch it.
- **A job can land on the wrong person,** mostly when the person it was meant for is not in the member list.
- **It can miss something, and not the same thing each time.** While making the story's endings, one run left out the lift, the main matter of that meeting. Four more runs of the same recording all found it. The organiser can add what is missing.
- **The pages were translated by a model.** The Hindi was corrected by hand, and so were the stamps and the main member lines in the other 14 languages. A native reader should check those 14 before real use.
- **It can't make an organiser honest.** Members see what was changed after the letters went out, but not what was corrected or left out before that. Deleting the whole group takes everyone's pages with it. Nobody is sent an alert: the change is on their page when they next open it.
- **A rambling chat still gives a rambling record.** Friends planning an evening came out as 14 matters, ten of them marked for checking. The organiser has to tidy that. Something raised twice is usually listed once, but not always, and each run comes out a little different.
- Some letters fall back to the plain version, which matches the record but is stiff: two or three in ten on the scripted meeting, four of six on the real recordings.
- A message for everyone takes one to two minutes to reach every language. The speaker's own voice works in 12 languages. Urdu, Nepali, Konkani and Maithili members read it, and can play the original.
- People talking at the same time is hard for any speech model. Expect mistakes there, which is why the organiser checks first.
- Recordings can be up to 30 minutes, or 15 on the public site (`MAX_MINUTES`).
- Meetings run in one process with one SQLite file. That suits a community tool, not thousands of meetings at once.

## Changing the words on the pages

The English is in the code, inside `t("…")`. The other 15 languages are in `static/words/`, one file each. After adding a line:

```
python -X utf8 -m app.words
```

It fills in only what is missing, so corrections made by hand are never overwritten. `python -X utf8 -m app.words ta-IN` does one language.

The story's lines are timed by hand to `sample/meeting.mp3`. If you make a new example recording, update `SAID` and `TURNS` at the top of `static/story.js` and the times at the top of `app/choices.py`, then run `python -m app.choices --again`.

The look, and the reasons for it, are in [DESIGN.md](DESIGN.md).

## Deploy

`Dockerfile` runs anywhere that takes a container, and allows 15 minutes a meeting and 25 meetings a day unless you set something else. `render.yaml` sets it up on Render. The public site runs there on the free plan, which sleeps after 15 minutes without visitors and wipes its disk each time, so read the note in that file.

`MEETINGS_PER_DAY`, `VOICE_REPLIES_PER_DAY`, `MESSAGES_PER_DAY` and `TALKS_PER_DAY` cap how much of your Sarvam credit a public link can spend. Messages cost the most: dubbing is ₹40 a minute for each language, so a 30-second message to a group with four languages costs about ₹60.

Faisla waits a few seconds rather than going over the calls a minute that Sarvam's basic plan allows. On a bigger plan, raise `SARVAM_RATE`.

## Tests

```
python -X utf8 -W ignore -m unittest
```

These 63 tests run the whole journey against a stand-in for Sarvam (`tests/fake_sarvam.py`), so they need no key. They check the app, not how accurate the models are. `python -X utf8 -m tests.demo` opens the app on top of the same stand-in, for working on screens.

## Credits

Real conversations: [Indic DiarBench](https://huggingface.co/datasets/sarvamai/indic-diarbench) by Sarvam AI, CC BY 4.0, shortened and with the volume evened out.

Type: [Eczar](https://fonts.google.com/specimen/Eczar), [Noto Serif](https://fonts.google.com/?query=Noto+Serif), [Yatra One](https://fonts.google.com/specimen/Yatra+One), [Anek](https://fonts.google.com/?query=Anek) and [Noto Nastaliq Urdu](https://fonts.google.com/noto/specimen/Noto+Nastaliq+Urdu), all under the SIL Open Font License. The logo is drawn from Yatra One's फ.
