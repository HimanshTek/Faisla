# Turning on "Talk about this letter"

A member can have a short live talk with a Sarvam Voice Agent about their letter, in their own language. The code is ready. The agent itself has to be made once, by hand, in your Sarvam account. Until then the button does not appear and everything else works as before.

It costs about ₹3.50 a minute. Faisla stops each talk after 3 minutes and allows 10 a day (`TALKS_PER_DAY`), so at most about ₹105 a day.

## 1. Make the agent

1. Sign in at <https://indus.sarvam.ai/samvaad/build/my-agents> and choose **Create from Scratch**. Call it Faisla.
2. On the **Variables** tab, add three **input variables**, spelled exactly like this. Leave "send to the LLM" on for all three.

   | Name | Default value |
   |---|---|
   | `member_name` | friend |
   | `group_name` | your group |
   | `record` | There is no record yet. |

3. On the **Instructions** tab, set the greeting. Type `@` to put in the variable, then use **Generate translations** so that every language has it.

   > Hello @member_name. I can tell you what was decided in the meeting. What would you like to know?

4. Paste this as the instructions. Where it says `@record`, `@member_name` and `@group_name`, delete the word and type `@` to pick the variable.

   ```
   You help @member_name understand what happened in a meeting of @group_name. This is everything you know:

   @record

   Rules:
   - Answer only from the record above. If it is not there, say that the record does not say, and that they can ask the organiser.
   - "Decided by the group" means it was agreed. "NOT decided" means it was not agreed. Never blur the two, and never say that something decided is already done.
   - Never guess what a person said, thought or promised.
   - Speak the way a polite neighbour would, in the language they use, with the respectful form of "you". One or two short sentences at a time.
   - You cannot change the record or take an answer. If they want to say that a job is done, or that they do not agree, tell them to use the buttons on their page.
   - If they ask for anything else, say kindly that you can only talk about this meeting.
   - When they have no more questions, say goodbye and end the call.
   ```

5. In **Settings**: set the starting language to Hindi, turn on **Switch language during call**, and allow all 11 languages. Set **Max call length** to 3 minutes. Choose any warm voice.
6. Try it in **test agent**, then **commit** a version. Without a committed version, Faisla cannot connect.

## 2. Tell Faisla which agent it is

Open **Deploy with code** (<https://indus.sarvam.ai/samvaad/deploy/with-code>). The examples there contain three ids. Add them to `.env` and restart:

```
VOICE_AGENT_ORG=
VOICE_AGENT_WORKSPACE=
VOICE_AGENT_APP=
```

Faisla uses your `SARVAM_API_KEY`. If Voice Agents refuses it, make a key under **Settings → API Key** there, and add it as `VOICE_AGENT_KEY`.

## 3. Check it

Open the example society, open someone's letter, and press **Talk about this letter**. Ask what was decided, then ask something the record does not say. It should tell you it does not know.

## What is sent

The browser never sees your key. The server asks Sarvam for an address that works once, and the browser connects to that. The agent is told the person's name, the group's name, and what their page already shows. It is not told the organiser's private notes about them.
