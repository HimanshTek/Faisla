# Faisla

**A yes only counts if you understood the question.**

Faisla (फ़ैसला, "decision") records a group's meeting, then takes each decision back to every person in their own language. They answer out loud and say what they are saying yes to, and only then is their voice the signature. It is for village and ward meetings, housing societies, self-help groups, parents' meetings and unions: groups where people speak different languages, talk over each other, and remember different things afterwards.

**Try it now: [faisla.onrender.com](https://faisla.onrender.com)**, no login needed. It runs on a free server that sleeps when nobody is using it, so the first page can take about a minute. Groups made there disappear when it sleeps.

**Watch the demo: [2 minutes on YouTube](https://youtu.be/e4w7zsGgP20)**, filmed in the real app with invented people and AI voices. There is also a [longer tour, under 5 minutes](https://youtu.be/xAfRs1veIHg), filmed before the pencil step described below.

![The front page. A decision is written in Odia, and all an English reader can make out is ₹18,000. They have pressed "Say yes", and the wooden stamp has stopped above the paper: "Yes to what? All you could read was ₹18,000. Hear it in your language first"](docs/front.jpg)

*The front page is the idea itself. Say yes to something you can't read, and the stamp won't come down. Hear it in your language, answer, and your voice is drawn as ink.*

## The one rule

**A yes stays in pencil until the person has shown, in their own words, what it was for.** Everything else here follows from that.

- "Yes, up to ₹18,000 for the lift repair" already says it. It goes straight into ink, and nobody is asked twice.
- A bare "yes" is kept, in pencil. The person is asked what they said yes to, and can say it in any language.
- "We're buying a new lift" is a yes to something else. It stays in pencil, the person hears the question again, and the organiser is told who has it mixed up and whether it is the matter, the amount or the result.
- **A no counts at once, and so does a question.** Nobody has to pass a test to object.

An *agreed* stamp is only inked in full when every person's yes is in ink. The rule is in one file, [`app/consent.py`](app/consent.py).

![The front page. The visitor said yes, and when asked what to, chose "A new lift". Their signature is still grey pencil, the stamp has stopped above the paper, and the page says: "That is not what was read out, so your yes stays in pencil. Try again"](docs/pencil.jpg)

*The same rule on the front page. Here you choose from three, and nothing you say leaves the page. In a real letter you say it in your own words.*

We tried the check on answers written for it. In the 42 we had spoken aloud by an AI voice in Hindi, Tamil, Telugu, Kannada, Bengali and Marathi, two full runs let in all 18 good answers and none of the 24 wrong or empty ones. Of 20 in English, none of the 11 wrong ones got through, and one of the 9 good ones would be asked to say it again. The first spoken run did let one through, ₹80,000 for ₹18,000, so amounts are now also compared as plain figures. And the translator is not told what the decision was, or it would help people pass.

## Why it's needed now

A name in the register does not prove that anyone agreed.

- **Signatures get forged, and minutes get held back.** In September 2025 a panchayat head in Himachal Pradesh [was suspended](https://www.tribuneindia.com/news/himachal/panchayat-pradhan-suspended-for-forging-gram-sabha-records) after an inquiry found forged signatures in the gram sabha register. Eleven villagers said the signatures weren't theirs. In July 2026 the Bombay High Court [upheld the disqualification](https://www.livelaw.in/high-court/bombay-high-court/bombay-high-court-disqualification-cooperative-housing-society-managing-committee-members-539914) of a housing society's committee members, who had held back the minutes of 13 meetings.
- **An honest signature can still mean nothing.** In the 2011 census, the last one with results, only about [26% of Indians](https://www.insightsonindia.com/2025/03/03/multilingualism-in-india-2/) spoke a second language. If you can't read the minutes, you can't say they're wrong, and you can't really agree to them either.
- **People move, and the language changes.** In a [2026 survey](https://india.unfpa.org/en/news/launch-south-india-interstate-migration-survey-2entity26) of 1,824 workers from other states in Karnataka, Kerala and Tamil Nadu, 81.3% reported communication barriers, and 56.9% planned to stay where they were working. The society, union or parents' group they join there meets in a language that may not be theirs.
- **It touches a lot of meetings.** The government counts [10.08 crore women in 92.30 lakh self-help groups](https://pib.gov.in/PressReleasePage.aspx?PRID=2297764), and names low literacy as one of the things that hold them back.
- **The government has seen the need too.** Its AI tool SabhaSaar turns recordings of village meetings into minutes, and [1.36 lakh panchayats](https://pib.gov.in/PressReleasePage.aspx?PRID=2298159) had used it by August 2026. Panchayat officials check and accept those minutes. **Faisla starts where the minutes end**: it goes back to each member, in their own language, and asks if they agree. That includes the person who missed the meeting, can't read the page, is new to the language, or was talked over.

## How people really talk

Nobody in a ward meeting keeps to one language. So there is a second example, a ward meeting of five people, acted by AI voices and put through the same steps as any recording. It has three things in it that go wrong in real rooms:

- **English that slips into Tamil.** Murugan starts in English and changes language four times in one breath: *"Last time also we gave, but வேலை நடக்கல. Work not happen."* It is read as one objection, and the ₹100 is stamped disputed.
- **Someone trying a language they are still learning.** Irfan answers in broken Kannada. In two of three test mixes, the speech model wrote his "I will give the money" down as "won't give". So his letter asks him again in Hindi, and that answer is the one that counts.
- **Two people talking between themselves while the meeting goes on.** The speech model writes the louder speaker's words down a second time, under other people's names. We found this in real recordings too: 81 of 582 lines, about one in seven, were copies of two or more words. Faisla now takes them out. Side talk nobody can make out is shown as side talk, with no name on it, and the organiser is told to make sure those people answer.

![Part of the front page. Murugan says: "Madam, one minute. ₹100. Last time also we gave, but", then goes on in Tamil and comes back to English. Beside it: "Half in English and half in Tamil, it is still one clear no", with the red stamp Disputed](docs/ward.jpg)

*What was said, as Faisla wrote it down, and what became of it. The people are invented and their voices are AI. It is on the [front page](https://faisla.onrender.com/#ward), with the sound.*

## What it does

Put a phone in the middle of the room and record. Then:

1. **It separates decisions from arguments.** Every matter is stamped *agreed*, *disputed* or *left open*, and you can tap it to hear the moment it was said. "Two people objected" never turns into "it was decided".
2. **It tells each person.** Everyone gets a letter and a voice note in their own language: what they agreed to do, what affects them, what is still unsettled.
3. **It asks each person.** Each decision is read out as a question. They answer in their own words, and the sound is drawn as a signature under that decision. A yes goes into ink by [the one rule](#the-one-rule).
4. **It shows who really agreed.** The organiser sees whose yes is in ink, whose is in pencil and why, who said no, and who hasn't answered. They can press any signature and hear it. A later no comes up again at the next meeting.
5. **It can't be changed quietly.** If the organiser corrects the record after the letters are written, each member's page shows what it said before, crossed out, with the date.

![Three decisions, stamped Agreed, Disputed and Left open. Beside each one is a line for Meena, Suresh, Farida and Raman: the shape of their voice in ink, or an empty dotted line with "no answer yet"](docs/signatures.jpg)

*From the example society. The people are invented and their voices are AI. The answers were understood by Faisla from the sound. Raman's lines are empty so that you can go in and answer.*

### Also there

- **A summary** of the whole meeting in a few sentences, in any of the 16 languages, ready to send on WhatsApp.
- **No smartphone?** The organiser opens that person's page on their own phone and hands it over. The record says so.
- **Jobs carry over.** The next meeting opens with what is still not done. If someone says "the pump is fixed", that job is ticked off, with the clip.
- **An agent prepares the next meeting.** It goes through the register by itself, and for everything still open writes the one question to ask and what has to happen first. The group decides.
- **Ask the record**, spoken or typed, in any language. The answer is the decision itself, with its stamp and its clip, never a sentence made up by a model.
- **Talk your letter over** with a live voice agent that answers from the record. Needs one set-up step, in [VOICE_AGENT.md](VOICE_AGENT.md).
- **Tell everyone something.** One person speaks for up to 30 seconds, and each member hears it in their own language, in that person's own voice where that is possible.
- **Keep a copy.** One button saves the register as a single file, recordings included, that opens without the internet and without Faisla.
- **16 languages** on every page, right to left in Urdu.

![The meeting's own page: its woven border, a short summary, and the decisions stamped in the margin, each with a button that plays the moment it was said and the answers people have given](docs/stamps.jpg)

![The group's register. A red cloth spine holds the index: Jobs, Meetings, Next meeting, Ask, People, Add a meeting. On the page beside it, three pink slips hang from a string, each with a job, a name and a date](docs/register.jpg)

*A group's page is a register bound in cloth. The spine is the way around, and the page beside it turns. Jobs nobody has finished yet hang on a string.*

![The Next meeting page. Two numbered questions: what to do about visitor parking, and what the monthly maintenance should be from January. Under the second, a pink strip says Meena Kulkarni must share the accounts first, by 5 January](docs/next.jpg)

*What the agent made of the example society. Both questions passed the check against the record.*

![The four members' letters, in Hindi, Kannada, English and Tamil](docs/letters.jpg)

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

**Answer for Raman.** On the front page, choose **Answer as Raman**. The page opens in Tamil, on the first decision Raman hasn't answered. Hear the question, say yes, and say what it was for (try getting it wrong first). Then choose **The organiser** at the top and open the December meeting under **Meetings**: Raman's signature is there. You can look at the example as any of the four people.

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
| **Dictate** | Hears a spoken answer, the one that becomes the signature, knowing the names and the situation. Also fills in the member list when the organiser simply says who is in the group | [`dictate`](app/sarvam.py) |
| **Sarvam 105B** | Finds decisions and jobs, writes each letter and summary directly in the reader's language, translates the record | [`_analyse`, `write_brief`, `write_summary`, `translate_many`](app/pipeline.py) |
| **Token Factory** (GLM 5.3 Flash) | Reads the same meeting separately, as a second opinion. The two models miss different things | [`_readings`, `_agreed_on`](app/pipeline.py) |
| **Token Factory** (EmbeddingGemma 2) | Finds the decisions nearest in meaning to a question, across languages, and matters that were listed twice | [`ask_record`, `_once_each`](app/pipeline.py), [`embed`](app/sarvam.py) |
| **Sarvam Prism** | Gives the verdicts: agreed, disputed or open? Did they really say yes? Whose voice is this? Was that answer a yes, a no or a question? Do their words show they know what they said yes to, and if not, what did they mix up? Is this decision what they asked about? Does this finished letter say what the record says? | [`_check_point`, `_check_promise`, `_suggest`, `read_reply`, `says_the_same`](app/pipeline.py), [`explained`](app/consent.py) |
| **Cowork** (Managed Agents) | Prepares the next meeting. The agent goes through the register by itself, matter by matter, and puts in order what is still open: what to ask, why it is not settled, and which job has to be done first | [`planner.py`](app/planner.py), [`plan.js`](static/plan.js) |
| **Content Studio** (Dubbing) | Turns one person's message into the other members' languages, in the same voice | [`start_dub`](app/sarvam.py), [`_message`](app/pipeline.py) |
| **Voice Agents** (optional, see [VOICE_AGENT.md](VOICE_AGENT.md)) | Talks a member through their letter, live. The key stays on the server | [`talk_address`](app/sarvam.py), [`talk.js`](static/talk.js) |
| **Mayura / Sarvam Translate** | Brings answers and typed words into English, and steps in when 105B leaves something out | [`translate`](app/sarvam.py) |
| **Bulbul** | Speaks each letter, the question before each answer, and the opening of the next meeting | [`speak`](app/sarvam.py) |
| **Document AI** | Reads a photo of the old minutes book, so unfinished jobs join the list | [`read_document`](app/sarvam.py) |

Spoken letters: Hindi, English, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil, Telugu. Written letters and every page also in Assamese, Konkani, Maithili, Nepali and Urdu.

## How it avoids putting words in people's mouths

- **The model never writes a quote or a time.** It can only point to line numbers in the transcript. Quotes and clips are cut from those real lines, and numbers it was not shown are thrown away.
- **The model that finds a decision does not judge it.** Prism separately reads the lines around it and gives a probability. Below 70%, the organiser is asked to listen.
- **The agent only reads.** It has four functions, all of them look things up, and only in this group's register. Prism checks every question it writes against the record: a wrong amount, a wrong name or a matter written about as if it were settled is thrown away, and the page uses a fixed sentence instead. A matter the agent forgets is put back.
- **A "Disputed" stamp must play the dispute.** Prism points at the line where someone objects most clearly, and the clip is stretched to include it.
- **"I didn't follow" is not a yes.** Someone says in Tamil that they didn't understand, and the chair says "everyone has agreed". That matter isn't stamped *Agreed*. It stays open, the organiser sees that person's own words, and their letter asks them again. We found this with a made-up 77-second street meeting: the earlier version stamped it *Agreed* in 28 readings of 28, and this one in none of 10. The check was also right on 15 short made-up meetings, each tried twice.
- **Nobody is quoted saying someone else's words.** When two people talk at once, the same words at the same instant are kept only with the person they belong to. If a name is doubtful, the line has none.
- **A name nobody said is flagged.** "Madam, street light" was once heard as "Adam Street light". A name in a decision that sounds like a mishearing is marked for the organiser.
- **A decision is worded so that you can say yes or no to it.** "Drain cleaning and monthly charge" is a topic. "Collect ₹100 a month from each house for drain cleaning" is a question. If people were asked for money, the amount is in it.
- **An answer is translated knowing the question.** Alone, a Tamil "I do not agree" came out as "I'm not allowed to". With the question beside it, that mistake is gone, and in a test of 14 answers in 9 languages, none was read as the opposite of what was said.
- **What a quote means is worked out by way of English.** Straight from Kannada into Marathi, a translator turned "I do not agree" into "I don't know". Now each line goes into English first, then into the reader's language. A meaning that has lost a sentence, gained an amount or only copied the sounds is asked for again, and if it still fails, nothing is shown.
- **Talk is not a decision.** Prism also asks what each thing was: a matter the group had to settle, or a story, an opinion, a joke. Only the first kind goes on the record.
- **Names are not fed to the listener.** Saaras can take a list of words to expect. Given the members' names, it wrote them into real recordings where nobody had said them, so Faisla does not send them.
- **Two different models read every meeting,** twice each. What both found goes on the record. What only one found has to pass a stricter check, and a decision found that way is marked for the organiser.
- **A matter that comes up twice is listed once,** but only if the two entries mean nearly the same, Prism calls them one matter, and both have the same stamp. A dispute is never folded into an agreement.
- **A voice gets a name only when two questions agree:** "whose voice is this?" and "which voice is Meena?". Otherwise it is left blank and the organiser listens and chooses.
- **A message in another language is checked before anyone hears it.** If the copied voice does not say the same thing, it is thrown away, and a plain translation is read out in an ordinary AI voice instead.
- **Every letter is read back before it is sent.** Prism checks what it claims about each matter and job, that no job was invented, that nothing decided is told as already done, and that it greets the right person. A letter that fails is written again, and after three tries a plain one built from the record goes out instead.
- **A summary is held to the same record,** with three more checks: every person with a job is named with the right job, nothing is in it that the record does not say, and no decision is worded like an order ("Pay ₹300 a month").
- **Letters are respectful.** One that uses the "you" meant for a child (तू, நீ, నువ్వు) is thrown away.
- **Amounts are checked in code.** A number in a decision that nobody said is flagged. A letter with a number that is not in the record is thrown away.
- **"They asked me" is not "I agreed".** A job without a clear yes is shown that way to everyone.
- **A person checks before anyone else sees it.** The organiser confirms the voices and the record first.
- **A record people have read isn't changed quietly.** Once the letters are written, members see the old wording of any decision that is changed or removed. Someone whose job is changed, moved or removed sees that too, and a line whose speaker is renamed says so ([`changes.py`](app/changes.py)). Corrections made before the first letters are not shown.
- **An answer never edits a decision.** It sits beside it. An unclear answer is not guessed at: the person picks what they meant.
- **An old answer isn't passed off as a new one.** If the organiser changes a decision, the answers given before that are marked, and those people are asked again.

## Privacy

- Uploading requires confirming that everyone knew they were being recorded.
- Nobody needs an account. Each person has a private link, and the organiser has a separate one. **Anyone who has a link can use it**, so treat links like keys.
- A login is optional. It only keeps your links together, so that you can find them on another phone. It is a name and a password, with no email or phone number, so a forgotten password cannot be reset (the links still work). Passwords are stored as scrypt hashes. After 8 wrong tries, that name has to wait 15 minutes. Deleting the login deletes the list and nothing else.
- Members hear only the moments behind a decision. They cannot play the whole recording.
- When someone answers a decision out loud, that short recording is kept as their signature. They are told before they speak. Only the organiser and that person can play it, and other members see only how many said yes and no. A new answer replaces the old one, and **Take it back** deletes the words and the sound. Tapping a button instead leaves no recording.
- Other recordings, of answers about jobs and of questions, are deleted once they are written down.
- On the front page, your voice never leaves your browser.
- A message for everyone uses the speaker's own voice, so the speaker has to tick a box first. Members are told it was made with AI and can play the original. Deleting the message, or that person, deletes all of it from this server.
- Deleting a meeting or group removes its recording, clips, notes and translations from this server. If the letters were already written, members still see that a meeting on that date was deleted, but nothing that was in it. A single decision that is removed stays on their pages, crossed out, until the meeting is deleted. Audio and text are sent to Sarvam for processing, under Sarvam's terms.
- When the organiser asks for the next meeting to be prepared, a Sarvam agent reads the open matters, what was said about them, the answers given, and the unfinished jobs. It works in a session on Sarvam's servers, and Faisla deletes that session as soon as the plan is ready. The plan here goes when any meeting of the group is deleted.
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

- **It has not been used by a real group yet.** It has been tried on real recordings of people talking (see above), but those were relaxed conversations, each in one language mixed with English. The meetings in three or four languages are acted, by AI voices, in a quiet recording.
- **Side talk can still leak.** In the ward example, two words that one neighbour whispered are still at the start of another person's line.
- **One misheard word can change a job.** In a real recording someone said they would *not* pay for the petrol, and Saaras heard that they would. The clip is there so the organiser can catch it.
- **A job can land on the wrong person,** mostly when the person it was meant for is not in the member list.
- **It can miss something, and not the same thing each time.** While making the story's endings, one run left out the lift, the main matter of that meeting. Four more runs of the same recording all found it. The organiser can add what is missing.
- **The pages were translated by a model.** The Hindi was corrected by hand, and so were the stamps and the main member lines in the other 14 languages. A native reader should check those 14 before real use.
- **Saying it back is judged by a model.** It can ask someone to repeat a good answer, or let a muddled one through, and we have only tried it on answers we wrote ourselves. The organiser sees the person's words beside the signature. If the model can't be reached, the yes is kept in pencil.
- **A voice signature isn't a legal signature.** It keeps what was said, and the organiser can hear it. It doesn't prove who was speaking: anyone with a person's link can answer as them.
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

`Dockerfile` runs anywhere that takes a container, and allows 15 minutes a meeting and 25 meetings a day unless you set something else. `render.yaml` sets it up on Render. The public site runs there on the free plan, which sleeps after 15 minutes without visitors and wipes its disk each time, so read the note in that file. There, the pages warn people and remind the organiser to save a copy. That follows from Render's own settings, or set `FORGETS` to `1` or `0` yourself.

`MEETINGS_PER_DAY`, `VOICE_REPLIES_PER_DAY`, `MESSAGES_PER_DAY` and `TALKS_PER_DAY` cap how much of your Sarvam credit a public link can spend. Messages cost the most: dubbing is ₹40 a minute for each language, so a 30-second message to a group with four languages costs about ₹60.

Faisla waits a few seconds rather than going over the calls a minute that Sarvam's basic plan allows. On a bigger plan, raise `SARVAM_RATE`.

## How the code is laid out

| Where | What it holds |
|---|---|
| [`app/consent.py`](app/consent.py) | The rule: when a yes counts |
| [`app/pipeline.py`](app/pipeline.py) | From a recording to decisions, jobs, letters and summaries |
| [`app/planner.py`](app/planner.py) | The agent that prepares the next meeting |
| [`app/changes.py`](app/changes.py) | What the organiser changed after the letters went out |
| [`app/sarvam.py`](app/sarvam.py) | Every call to Sarvam, in one place |
| [`app/routes/`](app/routes) | The pages' requests, one file for each part: groups, meetings, letters, proof, questions and so on |
| [`app/main.py`](app/main.py) | Starts it all, in under 100 lines |
| [`static/`](static) | The pages, in plain JavaScript with no build step |

## Tests

```
python -X utf8 -W ignore -m unittest
```

These 96 tests run the whole journey against a stand-in for Sarvam (`tests/fake_sarvam.py`), so they need no key. They check the app, not how accurate the models are. `python -X utf8 -m tests.demo` opens the app on top of the same stand-in, for working on screens.

## Credits

Real conversations: [Indic DiarBench](https://huggingface.co/datasets/sarvamai/indic-diarbench) by Sarvam AI, CC BY 4.0, shortened and with the volume evened out.

Type: [Anek](https://fonts.google.com/?query=Anek), [Yatra One](https://fonts.google.com/specimen/Yatra+One) and [Noto Nastaliq Urdu](https://fonts.google.com/noto/specimen/Noto+Nastaliq+Urdu), all under the SIL Open Font License. The logo is drawn from Yatra One's फ.
