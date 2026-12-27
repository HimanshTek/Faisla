// The questions someone asks before trusting this with a real meeting. Shown on the front page and beside the form that sets up a group.
import { CONFIG, h } from "./lib.js";
import { t } from "./i18n.js";

const CODE = "https://github.com/HimanshTek/Faisla";
export const facts = () => h("div.facts", {}, [
  [t("What does “{agreed}” mean?", { agreed: t("Agreed") }), t("When the matter ended, nobody in the room was still objecting, so the stamp is an outline and says “{room}”. It is inked in full only when everyone has said yes for themselves. If somebody objected and it was not settled, the stamp says “{disputed}”. If anyone says no afterwards, the record shows it, and the matter comes up again at the next meeting.", { room: t("in the meeting"), disputed: t("Disputed") })],
  [t("What if someone has no smartphone?"), t("Open their page on your phone and hand it to them. They hear everything in their own language and answer out loud. The record says that the answer was given on the organiser’s phone.")],
  [t("Does AI ever answer for a person?"), t("No. A voice signature is the recording of that person, just as they said it. AI voices only read out letters and questions, and play the invented people in the two examples. AI copies a real voice only for a message that its owner records for everyone and ticks a box for.")],
  [t("Who can hear the recording?"), t("The organiser can play the whole meeting. Everyone else can play the moments behind each decision. When the organiser deletes a meeting, its recording goes too. Sarvam, an Indian AI company, turns the sound into words.")],
  [t("How long and how big can a meeting be?"), t("Up to {n} minutes for one recording. Longer meetings can be added in parts. Faisla has been tried on real talks between three people and on acted meetings of four and five. It has not been tried in a big, noisy hall yet, so check the record before you send it.", { n: CONFIG.max_minutes })],
  [t("How long is our register kept?"), CONFIG.forgets ? t("Not for long on this free site. It deletes every group when it restarts, which can happen after 15 minutes without visitors. A login does not change that. Save a copy after each meeting: one file with the decisions, the jobs and everyone’s answers, with the sound. A group that wants to keep its register here for good can ask someone who knows computers to run Faisla for them.")
    : t("Until the organiser deletes it. The organiser can also save a copy at any time: one file with the decisions, the jobs and everyone’s answers, with the sound.")],
  [t("What does it cost, and who makes it?"), t("Trying it is free. One person built it for the Sarvam Year-End Hackathon. Anyone may read the code and run it for their own group."), h("a", { href: CODE, target: "_blank", rel: "noopener" }, t("See the code"))],
].map(([q, a, more]) => h("details", {}, h("summary", {}, h("h3", {}, q)), h("p", {}, a, more ? [" ", more] : null))));
