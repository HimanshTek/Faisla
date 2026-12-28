"""Click through the whole app with no key: python -X utf8 -m tests.demo, then open http://localhost:8100

Every recording gives the same scripted answer and every voice is a tone. For looking at screens only.
"""
import os
import tempfile

import uvicorn

from tests import fake_sarvam

base = fake_sarvam.serve()
os.environ |= {"VOICE_AGENT_ORG": "org1", "VOICE_AGENT_WORKSPACE": "space1", "VOICE_AGENT_APP": "agent1", "VOICE_AGENT_KEY": "voice-key", "VOICE_AGENT_URL": base + "/api/app-runtime",
               "SARVAM_API_KEY": "test-key", "SARVAM_BASE_URL": base, "FAISLA_DATA": tempfile.mkdtemp(), "POLL_SECONDS": "1", "SARVAM_RATE": "1000"}

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8100, log_level="warning")
