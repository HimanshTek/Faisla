"""Settings, read once from the environment (and .env if present)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    f = ROOT / ".env"
    if not f.exists():
        return
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            v = v.strip()
            if v[:1] in "\"'" and v[-1:] == v[:1] and len(v) > 1:
                v = v[1:-1]
            os.environ.setdefault(k.strip(), v)


_load_dotenv()

API_KEY = os.environ.get("SARVAM_API_KEY", "").strip()
API_BASE = os.environ.get("SARVAM_BASE_URL", "https://api.sarvam.ai").rstrip("/")
DATA = Path(os.environ.get("FAISLA_DATA") or ROOT / "data")
SAMPLE = ROOT / "sample"
MAX_MINUTES = int(os.environ.get("MAX_MINUTES", "30"))
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "80"))
MEETINGS_PER_DAY = int(os.environ.get("MEETINGS_PER_DAY", "40"))
VOICE_REPLIES_PER_DAY = int(os.environ.get("VOICE_REPLIES_PER_DAY", "600"))
MESSAGES_PER_DAY = int(os.environ.get("MESSAGES_PER_DAY", "5"))  # 30 seconds costs about ₹20 for every language
# A Voice Agent has to be made by hand in Sarvam's dashboard first: see VOICE_AGENT.md. Without these three and the key, the talk button is not shown.
VOICE_AGENT = tuple(os.environ.get("VOICE_AGENT_" + x, "").strip() for x in ("ORG", "WORKSPACE", "APP"))
VOICE_AGENT_KEY = os.environ.get("VOICE_AGENT_KEY", "").strip()  # its own key: Voice Agents refuses the ordinary one
VOICE_AGENT_URL = os.environ.get("VOICE_AGENT_URL", "https://apps.sarvam.ai/api/app-runtime").rstrip("/")
PLANS_PER_DAY = int(os.environ.get("PLANS_PER_DAY", "40"))  # next meetings prepared by the agent
TALKS_PER_DAY = int(os.environ.get("TALKS_PER_DAY", "10"))  # about ₹3.50 a minute
TALK_SECONDS = 180
AGENTS_URL = os.environ.get("SARVAM_AGENTS_URL", "https://chat.sarvamclaw.sarvam.ai").rstrip("/")  # the agent that prepares the next meeting
AGENT_MODEL = os.environ.get("AGENT_MODEL", "sarvam-105b")
TTS_MODEL = os.environ.get("TTS_MODEL", "bulbul:v4-flash")
STT_MODEL = "saaras:v4"
CHAT_MODEL = "sarvam-105b"
SECOND_MODEL = "glm5.3-flash"  # an open model on Sarvam's Token Factory, as a second pair of eyes
EMBED_MODEL = "embeddinggemma-2"
PRISM_MODEL = "sarvam-prism"
# Calls a minute that Sarvam's basic plan allows, less a margin. Waiting a few seconds is better than being turned away.
# On a bigger plan set SARVAM_RATE, such as 4 for four times as many.
_RATE = float(os.environ.get("SARVAM_RATE", "1"))
PER_MINUTE = {k: max(1, int(n * _RATE)) for k, n in {CHAT_MODEL: 54, SECOND_MODEL: 45, PRISM_MODEL: 108, EMBED_MODEL: 20, "/translate": 54}.items()}
POLL_SECONDS = float(os.environ.get("POLL_SECONDS", "5"))

DATA.mkdir(parents=True, exist_ok=True)
# Some hosts wipe the disk at every restart: Render does, unless a disk is attached at DATA. Then the pages say so before anyone relies on them.
FORGETS = (os.environ.get("FORGETS") or str(int(bool(os.environ.get("RENDER")) and not DATA.is_mount()))) not in ("0", "no", "false")

# Content Studio can speak these, in the voice of whoever recorded the message. It has its own code for Odia.
DUBS = {c: c.replace("od-", "or-") for c in ("hi-IN", "en-IN", "bn-IN", "gu-IN", "kn-IN", "ml-IN", "mr-IN", "od-IN", "pa-IN", "ta-IN", "te-IN", "as-IN")}

# code: (English name, own name, Bulbul voice or None when Bulbul cannot speak it)
LANGS = {
    "hi-IN": ("Hindi", "हिन्दी", "ritu_hi_customer_warm"),
    "en-IN": ("English", "English", "simran_en_customer"),
    "bn-IN": ("Bengali", "বাংলা", "roopa_bn_conversational"),
    "gu-IN": ("Gujarati", "ગુજરાતી", "pooja_gu_conversational"),
    "kn-IN": ("Kannada", "ಕನ್ನಡ", "sahana_kn_customer"),
    "ml-IN": ("Malayalam", "മലയാളം", "anagha_ml_companion"),
    "mr-IN": ("Marathi", "मराठी", "ishita_mr_conversational"),
    "od-IN": ("Odia", "ଓଡ଼ିଆ", "rashmita_or_companion"),
    "pa-IN": ("Punjabi", "ਪੰਜਾਬੀ", "anand_pa_conversation"),
    "ta-IN": ("Tamil", "தமிழ்", "meenakshi_ta_narration"),
    "te-IN": ("Telugu", "తెలుగు", "kavitha_te_conversation"),
    # Text only: Sarvam Translate covers these, Bulbul does not speak them yet.
    "as-IN": ("Assamese", "অসমীয়া", None),
    "kok-IN": ("Konkani", "कोंकणी", None),
    "mai-IN": ("Maithili", "मैथिली", None),
    "ne-IN": ("Nepali", "नेपाली", None),
    "ur-IN": ("Urdu", "اردو", None),
}
