"""Is this the same song? The same rules as src/dedupe.js: change both together (test/core.test.js compares them)."""
import re
import unicodedata

SLACK = 10  # seconds: further apart than this is a different recording
# Words in brackets or after " - " that do not make it a different recording. Anything else (live, remix, part 2...) does.
HARMLESS = re.compile(
    r"^((\d{4} )?(digital(ly)? )?remaster(ed)?( version)?( \d{4})?|(single|album|original)( (version|mix))?|(mono|stereo)( (version|mix))?"
    r"|(feat|ft|featuring|with|from) .*|bonus track|explicit|clean|official( music)? (audio|video))$"
)


def fold(text):
    s = re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFKD", str(text or "")))
    return unicodedata.normalize("NFC", s).lower().replace("'", "").replace("\u2019", "").replace("`", "")


def words(text):
    return " ".join("".join(c if unicodedata.category(c)[0] in "LNM" else " " for c in text).split())


def base_title(title):
    s = fold(title)
    extra = re.findall(r"\(([^)]*)\)|\[([^\]]*)\]", s)
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", s)
    main, *rest = re.split(r"\s[-\u2013\u2014]\s", s)
    main = re.sub(r"\s(feat|ft|featuring)\b.*$", " ", main)
    parts = [words(main)] + [w for w in (words(x) for x in [a or b for a, b in extra] + rest) if w and not HARMLESS.match(w)]
    return " ".join(p for p in parts if p) or words(fold(title))


def first_artist(artist):
    a = re.split(r"\s*[,;&/]\s*|\s+(?:and|feat\.?|ft\.?|featuring|x)\s+", fold(artist).strip())[0]
    return re.sub(r"^the ", "", words(a))


def key(title, artist):
    return (base_title(title), first_artist(artist))


def same_length(a, b):
    return not a or not b or abs(a - b) <= SLACK
