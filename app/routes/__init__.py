"""The HTTP API, one file for each thing a person does. Two kinds of private link: /g/<token> for the organiser, /m/<token> for one member."""
from . import groups, letters, logins, meetings, messages, next_meeting, proof, questions, samples

# In this order, because the first match answers: `delete anything` in meetings comes after the deletes that have a name.
ROUTERS = [logins.router, messages.router, questions.router, groups.router, meetings.router, next_meeting.router, proof.router, letters.router, samples.router]
