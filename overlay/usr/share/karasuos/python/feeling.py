"""Which of Karasu's faces fits what she is saying. Works on her own words, one sentence at a time.

Her AI may also name a feeling itself, by writing one like [happy] in front of a sentence.
"""
import re

# What an AI may write, and the picture it means. Several words share a picture.
TAGS = {"happy": "giggling", "smile": "giggling", "giggle": "giggling", "giggling": "giggling", "amused": "giggling", "playful": "giggling", "laughing": "giggling",
        "caring": "relieved", "affectionate": "affectionate", "love": "affectionate", "fond": "affectionate", "cozy": "affectionate", "warm": "affectionate",
        "gentle": "relieved", "relieved": "relieved", "calm": "relieved", "content": "relieved", "reassuring": "relieved",
        "sad": "crying", "crying": "crying", "sorry": "embarrassed", "embarrassed": "embarrassed", "shy": "embarrassed", "flustered": "embarrassed",
        "excited": "excited", "proud": "triumphant", "triumphant": "triumphant", "smug": "idle", "teasing": "mischievous", "mischievous": "mischievous", "sly": "mischievous",
        "curious": "confused", "confused": "confused", "puzzled": "confused", "worried": "shocked", "shocked": "shocked", "surprised": "shocked", "suspicious": "suspicious", "serious": "thinking",
        "focused": "thinking", "thinking": "thinking", "annoyed": "annoyed", "exasperated": "facepalm", "facepalm": "facepalm", "angry": "angry", "sleepy": "sleepy", "tired": "sleepy",
        "neutral": "speaking", "speaking": "speaking", "idle": "idle"}
TAG = re.compile(r"\s*[\[(]\s*(" + "|".join(TAGS) + r")\s*[\])]\s*", re.I)
PART = re.compile(r"\s*[\[(][ a-z]{0,14}$", re.I)      # a tag that has only half arrived

# First match wins, so the ones where a wrong face would hurt come first
CLUES = [(face, re.compile(p, re.I)) for face, p in (
    ("embarrassed", r"\b(my (mistake|fault|bad)|i was wrong|i got (that|it) wrong|i (messed|mixed) (that |it |them )?up|i('m| am) (so |really )?sorry,? (that|i)|i stand corrected|(you're|you are) right,? (i|that was|my)|i shouldn't have|oops|whoops)"),
    ("embarrassed", r"\bw-well|\beh\?!|you('re| are) (making me|embarrassing)|\bblush|can't just say (that|things|stuff)|flustered"),
    ("crying", r"\b(i('m| am) so sorry (to hear|for your|about)|sorry for your loss|that('s| is) (so |really )?(sad|heartbreaking|awful)|(we|it's all) lost|it's gone|can't be recovered|breaks my heart|i('m| am) (so |really )?sad)\b"),
    ("suspicious", r"\b(permanently|can't be undone|irreversible|erases?|back ?up first|make a backup|are you sure|double.?check|don't trust|sketchy|scam|be careful|careful with)\b"),
    ("shocked", r"\b(oh no|yikes|uh.?oh|wait, what|i can't believe|please don't|(\d+|almost) ?%? ?(left|empty))\b|\bwhat\?!"),
    ("affectionate", r"\bmochi\b|\b(proud of you|i('m| am) (really |so )?(happy|glad) (you're|you are|to see)|missed you|hugs?)\b"),
    ("excited", r"\b(ooh+|wow|amazing|no way|let me see|i love (this|that|it)|so (cool|exciting)|can't wait|congrat\w*|you did it|yay|hooray)\b"),
    ("triumphant", r"\b(all done|it works|that did it|fixed( it)?|solved|success\w*|finished|told you|nailed it|good as new|see\?)(?!\w)"),
    ("relieved", r"\b(phew|thank goodness|that was close|nothing('s| is) lost|you're safe|all (good|fine|safe)|nothing looks wrong|glad that('s| is) over|take a breath|it's okay|(you're|you are) (not alone|doing (great|well|fine))|here with you|take care of yourself|be gentle with yourself|one step at a time)\b"),
    ("facepalm", r"\b(please tell me|you didn't|oh dear|good grief)\b"),
    ("sleepy", r"\b(yawn\w*|sleepy|get some (sleep|rest)|go to (bed|sleep)|good ?night|so late|it's late|sweet dreams)\b"),
    ("mischievous", r"\b(i have an idea|our (little )?secret|don't tell|heh+|what if we|sneaky)\b"),
    ("giggling", r"\b(e?hehe\w*|haha\w*|ahaha\w*|pff+|that's (so )?funny|just kidding|kidding)\b"),
    ("annoyed", r"\b(how rude|not fair|hmph|that('s| is) annoying)\b"),
    ("thinking", r"\b(let('s| me) (check|look|see|have a look|find out|try)|give me a (second|moment|minute)|working on it|step (one|1)|first,|run \"|run `|type \"|try this)|`[^`]+`"),
    ("confused", r"\b(i('m| am) not sure|i don't (know|understand|follow)|hmm+|what do you mean|not sure (what|which|i))\b"),
    ("giggling", r"\b(welcome back|good (morning|afternoon|evening)|hello|hi there|hey,? you|i('m| am) (happy|glad)|yes!|sounds (great|lovely|fun|nice)|have fun|enjoy|you're welcome|anytime|good choice|nice one|lovely)\b"),
)]


def sentences(text):
    """[(start, sentence)]"""
    return [(m.start(), m[0]) for m in re.finditer(r"[^.!?\n]+[.!?~]*[\s\"')]*|[.!?\n]+\s*", text) if m[0].strip()]


def read(sentence):
    """The face for one sentence, or None when it is neutral"""
    for face, clue in CLUES:
        if clue.search(sentence):
            return face
    return None


def cues(text, first=None):
    """[(where in the text, face)]: when her face changes while she says this.
    first is the feeling of the line as a whole. A neutral sentence keeps the face she has."""
    out = [(0, first)] if first else []
    for at, s in sentences(text):
        face = read(s)
        if face and first and at == 0:
            continue                             # whoever wrote the line knows best how it starts
        if face and (not out or out[-1][1] != face):
            out.append((at, face))
    if not out or out[0][0] > 0:
        out.insert(0, (0, "speaking"))
    return out


def at(cue_list, where, fallback="speaking"):
    """Her face at this point of the text"""
    now = fallback
    for start, face in cue_list:
        if start <= where:
            now = face
    return now


def untag(raw, last=False):
    """(text without feeling words, [(where, face)]). While text still arrives, a half-written tag is held back."""
    out, found, i = "", [], 0
    for m in TAG.finditer(raw):
        out += raw[i:m.start()]
        found.append((len(out) + (1 if out and not out.endswith("\n") else 0), TAGS[m[1].lower()]))
        out += "\n" if "\n" in m[0] and out else " " if out else ""
        i = m.end()
    rest = raw[i:]
    half = None if last else PART.search(rest)
    return out + (rest[:half.start()] if half else rest), found


def merge(text, tagged):
    """What the AI said it feels, plus what her words show in sentences it didn't mark"""
    if not tagged:
        return cues(text)
    out = list(tagged)
    for at_, s in sentences(text):
        end = at_ + len(s)
        if at_ > tagged[0][0] and not any(at_ - 2 <= t < end for t, _ in tagged):
            face = read(s)
            if face:
                out.append((at_, face))
    out.sort(key=lambda c: c[0])
    return out if out[0][0] == 0 else [(0, "speaking")] + out
