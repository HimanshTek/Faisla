"""Every word on every page, in every language: python -X utf8 -m app.words [language codes]

Collects the English sentences from the pages and the server's messages, and asks Sarvam 105B for the ones a language does
not have yet. The result is static/words/<code>.json: plain text that anyone who speaks the language can correct. A line that
is already there is never overwritten, so corrections stay.
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import config, pipeline
from .sarvam import SarvamError

OUT = config.ROOT / "static" / "words"
TEXT = r'"((?:[^"\\]|\\.)*)"'
KEEP = re.compile(r"\{\w+\}|Faisla|JPG|PNG|WhatsApp|SARVAM_API_KEY|Sarvam 105B|Sarvam|PDF|MP3|M4A|WAV|API key|API|ffmpeg|\.env")

ASK = """You translate the screens of a phone app from English into {lang}. The app is called Faisla ("decision"). It records the
meetings of village and ward groups, housing societies, self-help groups and parents, and keeps a register of what was decided.
Readers may be old, or may not read much. Write simple everyday spoken {lang}, polite ("आप" in Hindi, and its equal in {lang}), in {own} letters.
Common words such as phone, link, meeting, WhatsApp, voice note and photo are fine, but write them in {own} letters.
Buttons are short commands to the app or short answers by the reader. Keep them as short as the English.
Words: register = the group's minutes book. stamp = the rubber stamp Agreed, Disputed or Left open on a matter. slip = a small paper slip
with one person's job. letter = the note one person gets after a meeting. organiser = the person who runs the group. record = what was written down.
"Disputed" means people did not agree. "Left open" means not decided yet. "Agreed" means the group agreed. "promise" = a job someone said they will do.
Keep everything inside braces, such as {{name}} or {{n}}, exactly as it is, and put it where it belongs in the sentence. {{app}} is the name of this app.
Never show whether a person is a man or a woman: choose wording that fits both, for example "{{name}} said ..." in the past.
Keep Faisla, Sarvam, numbers and quotation marks. Do not add anything."""
HINT = {
        "said yes, but not yet what to": "follows a person's name: this person agreed, but has not yet said in their own words what they agreed to. Do not show gender if you can avoid it",
        "said yes to something else": "follows a person's name: this person agreed, but had misunderstood and thought it was about a different matter. Do not show gender if you can avoid it",
        "in pencil": "follows a person's name under their signature: written with a lead pencil, so not final yet. Ink (a pen) means final",
        "Your yes is in pencil. Say in a few of your own words what it is for, and it is inked in.": "said politely to someone who agreed to a decision. in pencil = written with a lead pencil, not final yet. inked in = written over with a pen, so it is final. Your yes: your agreement",
        "Your yes is in pencil. What did you say yes to?": "in pencil = written with a lead pencil, not final yet. Your yes: your agreement. The question: what was the decision you agreed to",
        "Good. Your yes is in ink now, and it counts.": "in ink = written with a pen, so it is final. Your yes: your agreement",
        "In pencil: {n}. A yes is inked once the person has said what it is for.": "{n} is a number of people whose agreement is not final yet. in pencil = written with a lead pencil. inked = written over with a pen, final",
        "Yes, but still in pencil: {n}.": "{n} is a number of people whose agreement is not final yet. in pencil = written with a lead pencil",
        "That is not what was read out, so your yes stays in pencil. Try again": "in pencil = written with a lead pencil, not final yet. read out: read aloud to you",
        "₹18,000 from every home": "a possible answer to: what did you agree to? Every home pays ₹18,000", "A new lift": "a possible answer to: what did you agree to? Buying a new lift (elevator) for the building", "Repairing the lift, up to ₹18,000": "lift: elevator",
        "All four said yes, and all four could say what it was for": "four people agreed, and each could explain what they had agreed to",
        "That does not say yet what the matter is.": "to someone who only repeated yes: your words do not say what the decision is about", "They have it the wrong way round. Talk to them.": "to the organiser: this person believes the opposite of what was decided. Do not show gender",
        "That is not how this matter stands.": "to someone who said the opposite of what was decided", "{name} said yes, but to something else. Talk to them": "a heading for the organiser: this person agreed but misunderstood what it was about. Do not show gender",
        "{n} did not understand": "a few words under a rubber stamp. {n} is how many people at the meeting said they did not understand what was being decided. It must never sound like nobody understood",
        "{names} said they did not understand this, and gave no yes after that. So it is not stamped “{stamp}”. Explain it to them, or let their letter ask them.": "said to the organiser. {names} is one or more people. Do not show gender if you can avoid it. {stamp}: the word on a rubber stamp. letter: the message each member gets",
        "{names} did not understand this in the meeting, but said yes later in their own language. If nobody else objects, you can stamp it “{stamp}”.": "said to the organiser. {names} is one or more people. Do not show gender if you can avoid it. {stamp}: the word on a rubber stamp",
        "{name} has a question": "a heading for the organiser: this person asked something about a decision. Do not show gender if you can avoid it",
        "One person or more said in the meeting that they did not understand this. That is why it is not settled yet.": "It must never sound like nobody understood",
        "What do you want to ask?": "asked of somebody who pressed the button I have a question", "Ask out loud": "a button: say your question by voice",
        "Are the stamps and the jobs right? Then Faisla writes each person’s letter.": "stamps: the rubber stamps Agreed, Disputed, Left open. jobs: what people promised to do. letter: the message each member gets",
        "Check each stamp below before the letters are written.": "stamps: the rubber stamps Agreed, Disputed, Left open. letters: the messages for each member, not letters of the alphabet",
        "Is every slip right?": "slip: a small paper note with one person’s job on it",
        "Everyone in the meeting knew that it was being recorded": "a box to tick, about a recording made earlier",
        "This is not settled yet, because one person or more did not understand it": "the matter is not settled. One person or more did not understand it. It must never sound like nobody understood",
        "The organiser changed the record after this letter was written. The questions under it are up to date.": "the record: what was written down as decided at the meeting. letter: the message this person got",
        "Please answer today: this free site does not keep pages for long.": "in a message to a neighbour",
        "This free site deletes groups when it restarts, and these links stop working then. Send them now and ask for answers today.": "groups: groups of people who registered. links: web links to each person’s page",
        "These words were not clear enough to translate.": "the words somebody said in a recording",
        "in the meeting": "a few words under the rubber stamp Agreed: agreed in the meeting, not yet by each person",
        "everyone said yes": "a few words under the rubber stamp Agreed",
        "What do you say?": "a heading: we want your answer, yes or no",
        "Matters waiting for your answer: {n}. Here is the first.": "{n} is a number of matters from the meeting",
        "See everything from the meeting": "a button",
        "Yes, it should": "a button, the answer to: Should it be done? (Hindi: हाँ, होना चाहिए)",
        "No, it should not": "a button, the answer to: Should it be done? (Hindi: नहीं होना चाहिए)",
        "The group has not decided this yet. Should it be done?": "asked politely of one member. it: the matter just named, such as repairing a road",
        "Share the letter": "a button: choose how to send the letter to this person",
        "Share their page": "a button: choose how to send this person the link to their page",
        "What it says:": "followed by the same message in the reader's language",
        "Use this recording": "a button",
        "Save and add a meeting": "a button: save the group, then add its first meeting",
        "Check the spelling of each name, then save.": "an instruction",
        "Save a copy": "a button: download a copy of the register as a file",
        "Saved on {date}": "written on a file: the day this copy was made",
        "Collecting the register…": "the app is busy putting the register into one file",
        "How long is our register kept?": "register: the book in which a group writes down its meetings",
        "This free site does not keep groups for long.": "groups: the registers people make on this website",
        "Hello {name}. This is your own page from {group}. After each meeting it tells you what was decided and asks if you agree. Open it here:": "a WhatsApp message to one member; a link follows",
        "Keep this link to yourself, because answers from it count as yours.": "to one member: do not share the link",
        "hundred rupees is fine for me. The private company did good work in the next ward. They came every week and there was no smell even in the rains. We can start from January itself.": "spoken by a man in a meeting. fine for me: I agree to pay 100 rupees",
        "You solve it. Then let us start from January. Is everyone okay with that?": "spoken by a woman who runs the meeting",
        "Keep this file private. It has people’s names, words and voices.": "do not share this file",
        "Ward meeting": "a meeting of the people who live in one part of a town (ward: वार्ड)", "Before you trust it with a meeting": "a heading over questions people ask before they start using the app", "He tried to say it in Kannada, so he is asked again in Hindi": "Irfan is a man; speak of him with respect",
        "Half in English and half in Tamil, it is still one clear no": "no: a person's refusal. The person mixed two languages but clearly refused", "Madam, one minute. ₹100. Last time also we gave, but the work did not happen. First you do the cleaning, then the money. Now I do not agree.": "spoken by a man in a meeting", "Yes madam, okay. I will give the money, but at the end of the month, after my salary.": "spoken by a man in a meeting",
        "All right, Murugan, I understand. The ₹100 will not be final today. At the next meeting I will show the old accounts.": "spoken by a woman, respectfully. accounts: the written record of money spent (Hindi: हिसाब), not a login", "Two neighbours talk between themselves, so nobody is quoted for it": "their private talk is not written down as if they had said it to the meeting", "In Tamil, too quiet to make out": "two people spoke softly in Tamil; the words could not be understood",
        "About SabhaSaar": "a link. SabhaSaar is the name of a government service", "Open Selvi’s page": "a button. Selvi is a person", "Open the ward’s register": "a button. register: the book in which a group writes down its meetings",
        "Jobs still to do": "a heading over tasks people took on", "No jobs pending": "every task is finished",
        "Earlier jobs": "a heading: tasks from older meetings", "Jobs still to do: {n}": "{n} is a number of tasks", "Open it here": "a button: open this person's page on the phone in your hand",
        "Acted ward meeting": "the title of a sample recording with invented people", "Typed, so there is no voice": "note under a person's answer: they typed it and did not speak", "Tapped a button, so there is no voice": "note under a person's answer: they pressed a button and did not speak", "Given on the organiser’s phone": "note under a person's answer: they answered on the phone of the person who runs the group",
        "Asked what it was about:": "followed by what the person said when asked what they had agreed to", "That is something else. Talk to them.": "to the organiser: the person's words are about another matter, so talk to that person", "Working it out…": "the app is busy",
        "What did you say yes to?": "a friendly question to someone who agreed to a decision: what was the decision about", "Say it in your own words": "a button: speak", "Or type it": "a label over a text box",
        "What you said it was about:": "followed by the reader's own words", "See the code": "a link to the source code of the app", "What does “{agreed}” mean?": "{agreed} is the word on a rubber stamp",
        "No. A voice signature is the recording of that person, just as they said it. AI voices only read out letters and questions, and play the invented people in the two examples. AI copies a real voice only for a message that its owner records for everyone and ticks a box for.": "letters: the messages sent to each member (Hindi: चिट्ठी, पत्र), not letters of the alphabet",
        "Meena wants to raise the monthly fee, and will show the accounts next time. You could see them sooner, if somebody asks.": "Meena is a woman; speak of her with respect. accounts: the society's written record of money spent (Hindi: हिसाब), not a login", "Nobody asked to see the accounts sooner, so there is no slip with a date on it.": "accounts: the society's written record of money spent (Hindi: हिसाब), not a login", "Since the meeting, {names} said no to this: {title}": "{names} is a list of people; {title} is a decision",
        "This was agreed in the room. Since then, {names} said no, so it comes up again at the next meeting.": "{names} is a list of people",
        "Ask": "a short button beside a person who has not answered yet: ask this person for an answer", "said yes": "follows a person's name: this person said yes. Do not show gender if you can avoid it", "said no": "follows a person's name: this person said no", "asked a question": "follows a person's name",
        "no answer yet": "follows a person's name: this person has not answered", "Signed": "on a button, once the answer has been given: it is signed", "Say it now": "on a button while the microphone is on: speak now", "Say yes": "a button: say yes out loud", "Say no": "a button: say no out loud",
        "A yes only counts if you understood the question": "the headline of the site. yes: someone's agreement to a decision. question: what they were asked to agree to", "I can read this": "a button: I know this language", "Start again": "a button", "Take it back": "a button: delete the answer I gave", "Answer as Raman": "a button: Raman is a person; answer in Raman's place",
        "Now sit where Raman sits": "Raman is a person; speak of Raman with respect. An invitation to take part in a short acted meeting from Raman's chair", "Open this register": "register: the book in which a group writes down its meetings", "in Hindi": "follows a person's name: this person answered in the Hindi language", "in Kannada": "follows a person's name: this person answered in the Kannada language", "in English": "follows a person's name: this person answered in the English language",
        "On paper, a signature is only a name. Here it is the person’s own answer, given in their own language, and it can be played back.": "played back: the sound can be heard again", "Yes: {yes}. No: {no}. No answer yet: {left}.": "{yes}, {no} and {left} are numbers of people", "Sign with your voice": "a button: record your spoken answer, which stands as your signature",
        "You": "label over the words you yourself said", "Yes": "an answer to a question", "Stop": "a button: stop the replay", 
        "Next question": "a button", "And the others?": "a short button: did the other people get a letter too?", "Hindi": "name of a language", "Kannada": "name of a language", "English": "name of a language",
        "Raman does not understand {language}.": "Raman is a person; speak of Raman with respect. {language} is the name of a language", "Take your seat": "a button: sit down, the meeting is starting", "Drag to look around": "move your finger on the screen to turn your head",
        "Hear it with the meaning": "a short button, 2 to 5 words: hear it again with the meaning", "You followed that one.": "you understood that one correctly", "I could not follow": "a button: I did not understand what they said",
        "Sit in on a meeting": "a short button, 2 to 5 words: sit in a meeting and listen", "Sit through it again": "a button: watch the whole meeting again", "You are Raman": "a story begins: you play a person called Raman",
        "Now the maintenance. From January, I want it to be ₹3,000 instead of ₹2,500.": "spoken by a woman. maintenance: the monthly fee that flats pay to the housing society", "The meeting is over.": "it has ended", 
        "That evening, Meena sends you this": "Meena is a woman; speak of her with respect", "Is everyone here? Let us start. I am Meena, and I am running today’s meeting.": "spoken by a woman", "Yes, I will put the accounts in the WhatsApp group by 5 January.": "spoken by a woman. accounts: the society's written record of money spent (Hindi: हिसाब), not a login",
        "Ask Meena for the accounts": "accounts: the society's written record of money spent (Hindi: हिसाब), not a login", "Meena, can you share the accounts before that?": "accounts: the society's written record of money spent (Hindi: हिसाब), not a login", "The accounts are not ready yet": "accounts: the society's written record of money spent (Hindi: हिसाब), not a login", "Suresh has the accounts": "accounts: the society's written record of money spent (Hindi: हिसाब), not a login",
        "You asked for the accounts. What did Meena answer?": "Meena is a woman; speak of her with respect. accounts: the society's written record of money spent (Hindi: हिसाब), not a login", "All right, nothing is decided on this yet. Next time we will look at the accounts, then talk.": "accounts: the society's written record of money spent (Hindi: हिसाब), not a login", "No, the idea was dropped": "an answer: the proposal was given up",
        "Late": "the date for this job has already passed", "What": "a form label: what is the job", "Send": "send the letter link to someone", "Change": "a button: edit this person", "Answer": "a button: reply to this",
        "Listen": "a button: play the sound", "Done": "a rubber stamp: this job is finished", "Agreed": "a rubber stamp", "Disputed": "a rubber stamp", "Left open": "a rubber stamp", "done": "this job is finished",
        "Open it": "a button: open the link", "Close": "a button: close this box", "Copy": "a button: copy the text", "Stopped": "the work stopped because of an error", "This is": "followed by a list of people's names",
        "Use it": "a button: use the recording kept on the phone", "Keep it": "a button: do not delete", "Not sure": "in an empty box: how many people spoke", "People": "heading: the members of the group",
        "What you said you would do": "heading over the jobs that you, the reader, promised to do yourself", "Not done after all": "a button: undo 'done', this job is not finished yet",
        "Go to: {title}": "jump to the matter called {title}", "Listen to voice {n}": "voice number {n}", "Voice {n}": "voice number {n}", "Change {name}": "heading: edit the details of the person called {name}",
        "It is very quiet. Move the phone closer to the people talking.": "the sound reaching the phone is too faint", "Needs you: name the voices": "the app is waiting for you to do this", "Needs you: check the stamps": "the app is waiting for you to do this",
        "Faisla is not sure where this one ended up. Listen, then stamp it yourself.": "not sure whether the group agreed or not", "Look again": "a button: search the recording again for decisions", "I agree": "a button: my answer is yes",
        "Correct": "a button: fix a mistake in this", "Correct this": "heading: fix a mistake in this", "Read the line": "a button: show the words", "Keep this link safe": "do not lose it or share it", "Find the decisions": "a button",
        "Register of meetings": "written on the cover of the book", "Forget": "a button: stop showing this group on this phone", "What was decided": "heading of a page", "Read this page in": "followed by a list of languages",
        "Your registers on this phone": "heading over a list of groups", "Letters": "heading", "called off": "this job is no longer needed", "Someone’s job": "a button: the thing to add is a job for one person",
        "Remove": "a button: take this person out", "By when": "a form label for a date", "{n} min": "length of a recording in minutes", "Letters for {name}": "heading", "Let it pass": "an answer: say nothing about it, let the talk go on", "Take it out": "a button: remove this page from my list", "What you caught": "heading of your notebook: the words you were able to understand in the meeting", "Play": "a button: play the sound",
        "Speed": "how fast a recording plays", "Speed {n}": "how fast a recording plays, such as 2 times", "Log in": "a button: enter your name and password (लॉग इन)", "Make a login": "make a name and password for yourself (लॉग इन)",
        "The organiser": "the person who runs the group", "Runs the group": "about a person: they are the organiser", "Tamil": "name of a language", "Show what they mean": "a button: show the meaning of what people say",
        "Back one line": "a button: hear the last sentence again", "Skip this line": "a button: go to the next sentence", "Skip to your turn": "a button: go forward to where you have to answer", "Now playing": "the recording that can be heard now",
        "Place in the recording": "how far into the recording", "Next decision": "a button: jump to the next decision in the recording", "Leave the meeting": "a button", "Walk into the example society": "heading: open the made-up housing society as one of its people",
        "Look at the example as": "followed by names of people: see the page the way that person sees it", "Your pages, {name}": "heading over the reader's own registers and letters", "A meeting needs you": "a meeting is waiting for you to check it", "Tried on real conversations": "heading: the app was tested on recordings of real people talking",
        "The words stay with the decision": "heading: every decision keeps the recorded words that prove it", "Aquarium visit plan": "a matter people talked about: going to see an aquarium", "See the source": "a link: where the recordings come from", "Say nothing": "an answer: stay silent",
        "Hear the whole meeting": "a button: play the full recording", "First time here": "a button: I do not have a login yet (say it without a word that is only for a man or a woman)", "See the register": "a button: look at the group's minutes book", "All right.": "said in agreement",
        "Yes.": "said in agreement", "Fine then, I will pay for the petrol, and you pay for the momos.": "spoken by a woman to a friend", "I will pay for the petrol. I will pay for the momos.": "spoken by a woman to a friend", "Let us do that. Then tonight I will make the coffee.": "spoken by a woman to a friend",
        "I was thinking we should plan a trip. Let us go to Udaipur.": "spoken by a woman to friends", "Meena will show the accounts next time. You could see them sooner, if somebody asks.": "accounts: the society's written record of money spent (Hindi: हिसाब), not a login", "You asked for the accounts, so Meena has a slip to share them.": "accounts: the society's written record of money spent (Hindi: हिसाब), not a login", "Nobody asked for the accounts, so nobody promised them.": "accounts: the society's written record of money spent (Hindi: हिसाब), not a login",
        "Put the accounts in the WhatsApp group": "accounts: the society's written record of money spent (Hindi: हिसाब), not a login", "Raman ji? All right, let us go on.": "spoken by a woman, respectfully, to an older man called Raman", "Increase maintenance from ₹2,500 to ₹3,000 from January": "maintenance: the monthly fee that flats pay to the housing society",
        "Add the registers from this phone to the login: {names}": "a tick box: the registers already on this phone are put into the login too",
        "You said you cannot agree yet, so the lift is stamped {disputed} and not {agreed}.": "the blanks are the words on two rubber stamps",
        "The organiser changed this on {date}. Before that, it said:": "it: a written decision or job. The old wording follows",
        "The organiser added this on {date}, after the letters went out.": "letters: the messages sent to each member (Hindi: चिट्ठी, पत्र), not letters of the alphabet", "The organiser removed this on {date}, after the letters went out.": "letters: the messages sent to each member (Hindi: चिट्ठी, पत्र), not letters of the alphabet. removed: took it out of the record",
        "The organiser gave you this job on {date}, after the letters went out.": "letters: the messages sent to each member (Hindi: चिट्ठी, पत्र), not letters of the alphabet. job: a task, not employment", "The organiser gave this job to someone else on {date}.": "job: a task, not employment",
        "The organiser deleted the meeting of {day} on {date}.": "both blanks are dates: the meeting was held on {day}, and it was deleted from the app on {date}", "The organiser changed the name on this line on {date}.": "line: one sentence in the written record. name: who said it",
        "The letters are already written, so members can see what this said before.": "letters: the messages for each member (Hindi: चिट्ठी, पत्र), not letters of the alphabet. They can see the old wording as well", "Members will see that you deleted it, but not what was in it.": "it: a meeting",
        "You changed the record after the letters were written, so they are out of date. Members can already see what you changed.": "letters: the messages sent to each member (Hindi: चिट्ठी, पत्र), not letters of the alphabet. record: the written account of the meeting",
        "The letters are already written. To correct who said something, tap that line in the transcript.": "letters: the messages sent to each member (Hindi: चिट्ठी, पत्र), not letters of the alphabet. transcript: everything that was said, written down",
        "No date": "a job without a date", "Summary": "a short label: the whole meeting in a few sentences", "Summary of the meeting": "heading above a few sentences that tell what happened in the whole meeting", "You changed the record. When you write the letters again, this summary is rewritten too.": "the record is the written account of the meeting; letters are the messages posted to each member (chitthi, patra), not letters of the alphabet"}


def strings() -> list[str]:
    """In the order they appear, each once."""
    found = []
    for f in ("home.js", "app.js", "lib.js", "story.js", "desk.js", "talk.js", "nav.js", "sign.js", "facts.js", "save.js", "plan.js"):
        found += re.findall(rf"\b[tw]\(\s*{TEXT}", (config.ROOT / "static" / f).read_text(encoding="utf-8"))
    app = config.ROOT / "app"
    for f in (*sorted((app / "routes").glob("*.py")), app / "audio.py", app / "sarvam.py", app / "pipeline.py"):
        code = f.read_text(encoding="utf-8")
        found += re.findall(rf"(?:Fail\(\d+, |\bmissing\(|AudioError\(|SarvamError\(|error=){TEXT}", code)
    code = (config.ROOT / "app" / "sarvam.py").read_text(encoding="utf-8")
    found += re.findall(rf"return {TEXT}\n", code[code.index("def _explain"):code.index("detail = ")])
    ways = json.loads((config.SAMPLE / "choices.json").read_text(encoding="utf-8"))["ways"].values()  # what Faisla wrote about each ending of the story
    ended = [x for way in ways for x in (*(p["title"] for p in way["points"]), *(p["task"] for p in way["promises"]))]
    return list(dict.fromkeys([*(json.loads(f'"{s}"') for s in found), *ended, *pipeline.LETTER, *pipeline.ASKS.values()]))


def fits(english: str, text: str, lang: str) -> bool:
    """The same blanks, the same numbers, the app's own name (it is also the word for "decision"), the right script, and not wildly longer."""
    blanks = lambda s: sorted(re.findall(r"\{\w+\}", s))
    return (bool(text) and ("Faisla" in text or "Faisla" not in english) and blanks(english) == blanks(text) and text.count("{") == len(blanks(text)) and pipeline.numbers(KEEP.sub("", text)) <= pipeline.numbers(KEEP.sub("", english)) | pipeline.counted(english)
            and pipeline.in_script(KEEP.sub("", text) or "x", lang, 0.12) and len(text) <= 3 * len(english) + 24)


def translate(lang: str) -> tuple[int, list[str]]:
    name, own = config.LANGS[lang][:2]
    file, want = OUT / f"{lang}.json", strings()
    have = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    have = {s: have[s] for s in want if s in have}
    for heat in (0.1, 0.3, 0.5, 0.6):
        left = [s for s in want if s not in have]
        for i in range(0, len(left), 16):
            batch = left[i:i + 16]
            hints = "\n".join(f'"{s}": {HINT[s]}' for s in batch if s in HINT)
            try:
                got = pipeline.sarvam.chat_json(ASK.format(lang=name, own=own), (f"What some of these mean:\n{hints}\n\n" if hints else "") + "Translate:\n"
                                                + json.dumps({str(n): s.replace("Faisla", "{app}") for n, s in enumerate(batch, 1)}, ensure_ascii=False, indent=0),
                                                json.dumps({str(n): "" for n in range(1, len(batch) + 1)}), heat)
            except SarvamError as e:
                print(f"{lang}: {e}")
                continue
            for n, s in enumerate(batch, 1):
                text = pipeline._text(got, str(n)).strip('"').replace("{app}", "Faisla")  # sent as a blank, or it comes back as the ordinary word for "decision"
                text = text if re.search(r"[.!?…:]$", s) else text.rstrip("।۔.")  # a heading or a button ends without a full stop
                if fits(s, text, lang):
                    have[s] = text
        if len(have) == len(want):
            break
    OUT.mkdir(exist_ok=True)
    file.write_text(json.dumps({s: have[s] for s in want if s in have}, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(have), [s for s in want if s not in have]


def main() -> None:
    langs = sys.argv[1:] or [c for c in config.LANGS if c != "en-IN"]
    print(len(strings()), "sentences")
    with ThreadPoolExecutor(4) as ex:
        for lang, (n, missing) in zip(langs, ex.map(translate, langs)):
            print(f"{lang}: {n} ready" + (f", {len(missing)} still in English: {missing[:4]}" if missing else ""))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
