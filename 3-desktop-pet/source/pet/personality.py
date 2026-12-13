"""Byte's personality: what he says when you copy something, plus his idle
musing. Entirely local - the app never touches the network."""

import random
import re

CODE_HINTS = re.compile(
    r"(^\s*(def|class|function|const|let|var|public|private|import|from|return|"
    r"if|for|while|try|catch|except|SELECT|FROM|WHERE|#include|package|fn|"
    r"impl|struct|async|await|=>|;\s*$)|[{};]\s*$|</?[a-zA-Z][^>]*>|"
    r"\b[A-Za-z_][A-Za-z0-9_]*\s*\([^)]*\)[\s:{;]|\b\d+\.\d+\b|=>|\{\{|"
    r"::|\bself\.|\bconsole\.log\b|</)",
    re.MULTILINE,
)

URL_RE = re.compile(r"https?://\S+|www\.\S+")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
NUMBER_RE = re.compile(r"\b\d[\d,._]*\b")
PATH_RE = re.compile(r"(^|\s)([A-Za-z]:\\|\\\\|/usr/|/home/|/etc/|/)")

# (weight-bearing predicates are checked in order; first match wins)
REACTIONS = [
    ("url", URL_RE, [
        "a URL! I could fetch it but I have no thumbs. Or internet.",
        "another link for the collection of links I will never click.",
        "web address. My favourite kind of string.",
        "I saved it. In my head. In a very small head.",
        "that's 3 links this week. I'm building a web crawler out of spite.",
    ]),
    ("email", EMAIL_RE, [
        "an email address! I have none. Deliberately.",
        "somebody's address. I'd reply, but I'd have to sign it 'The Hamster'.",
        "I memorised it and immediately forgot it. Very secure.",
    ]),
    ("path", PATH_RE, [
        "a file path. Is it safe in there? Is anyone in there?",
        "directories! the hamster respects a good directory structure.",
        "that's a path. I would walk it, but I have short legs.",
    ]),
    ("code", CODE_HINTS, [
        "is that... code? It looks like the thing that bit my cage.",
        "code! I can't read it but I respect the vibes.",
        "syntax! beautiful. I would contribute but I only know 'while True: nap'.",
        "you copied code. somewhere, a hamster just felt proud of you.",
        "that has more semicolons than I have whiskers.",
    ]),
    ("number", NUMBER_RE, [
        "a number. Nerd things recognise each other.",
        "numbers! I have 4 teeth. That's my number.",
        "is that a measurement? I measure things by how long I nap.",
        "a number! my favourite kind of magic.",
        "that's at least 3. 3 is a good number of snacks.",
    ]),
]

LONG_TEXT = [
    "whoa, that's a lot of text. my eyes are mostly for looking respectable.",
    "that's a whole essay. I summarised it as 'words'.",
    "so many characters! I've read more in the last nap.",
    "I can't hold all of that. My working memory is 8 bits and one of them is a nap.",
]

ONE_WORD = [
    "one word. very efficient. I respect it.",
    "a single word! minimal. like my entire personality.",
    "one word?! you could have just said it out loud.",
    "hmm. one word. that's what I said when they opened my cage.",
]

WHITESPACE = [
    "you copied... nothing? or everything? my tiny brain can't tell.",
    "blank. intriguing. very zen. I respect the void.",
    "that's just air. are you testing me? you ARE testing me.",
]

SHORT_PHRASE = [
    "noted. filed under 'things'.",
    "copy that. literally. that's what you did.",
    "hm. I've filed this under 'probably important'.",
    "okay. that means nothing to me but I support you.",
    "roger. that's hamster for 'I have no idea but yes'.",
]

DEFAULT = [
    "ah, words. my favourite kind of shape.",
    "copied! now it's in my head rent-free.",
    "I read that. well, I looked directly at it with confidence.",
    "hm. adding 'the thing' to my mental archive.",
]

WAKING = [
    "oh! you're back. I was NOT sleeping.",
    "hi hi hi! I was dreaming about snacks.",
    "you're alive! hello, human.",
    "back already? time is fake but I'm glad.",
]

SLEEPING_NOTES = [
    "zZ... bytes... zZ...",
    "snore... 0x0A... snore...",
    "dreaming of a sunflower seed the size of a car...",
]

LANDING = [
    "ow. physics!",
    "whoa! okay. okay.",
    "landed! that was 3% luck, 97% fur.",
    "I'm fine. everything is fine. mostly.",
]


def pick(options):
    return random.choice(options)


def react_to_clipboard(text):
    """Return a short, in-character remark about what the user copied."""
    if text is None:
        return pick(WHITESPACE)
    t = text.strip()
    if not t:
        return pick(WHITESPACE)

    words = t.split()

    # Order matters: structured things are more interesting than "contains a number".
    for _kind, pattern, lines in REACTIONS:
        if pattern.search(t):
            # a bare number is weak evidence; only call it a number if that is
            # basically the whole thing
            if _kind == "number":
                digits = NUMBER_RE.findall(t)
                if len(digits) != 1 or len(words) > 3:
                    continue
            return pick(lines)

    if len(words) == 1:
        return pick(ONE_WORD)
    if len(t) > 400:
        return pick(LONG_TEXT)
    if len(words) <= 6:
        return pick(SHORT_PHRASE)
    return pick(DEFAULT)