"""Re-wrap finished translations: the same words and tags, better line breaks. No language model, no game constants.

The caller gives the window (``Box``) and what the game's tags mean (the plugin's ``get_reflow_rules``). A page is
re-broken only when a line is too wide, reads badly (a hanging short word, a lone word, one word of a neighbouring
sentence) or can be shorter without reading worse. Pages whose breaks carry meaning (lists, headers) are left alone.
The word lists are for Ukrainian, as in ``core.typesetter``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

from core.tag_utils import ANY_TAG_PATTERN_STR
from core.typesetter import HANGING_WORDS

_TAG = re.compile(ANY_TAG_PATTERN_STR)
_WORD = re.compile(rf"(?:{ANY_TAG_PATTERN_STR}|\S)+")
_LABEL = re.compile(rf"(?:{ANY_TAG_PATTERN_STR})+ +[—–]")    # a drawn tag, then a dash: not a leading dash
_SENTENCE_END = ".!?…"
_SOFT_END = ",;:—–"
_CLOSERS = '»"”) '
# Longer link words that read badly at a line end: avoided when a layout is chosen, no reason to touch a page.
_WEAK_ENDS = frozenset(
    "якщо щоб коли якби хоча мов наче ніби аби або але адже між перед через біля крім замість серед проти після щодо "
    "без твій твоя твоє твої твоїй твоїм твоєї твою мій моя моє мої моїй моєї мою наш наша наші нашій ваш ваша ваші "
    "вашій свій своя своє свої своїй своєї свою своїх цей ця ці цього цієї цю цим цій той та те тих тим тій такий така "
    "таке такі так який яка яке які якому кожен кожна весь вся всі усі дуже ще вже один одна два три я ти ми ви він "
    "вона вони".split())
_JOINERS = frozenset("і й та а або чи але бо що щоб".split())
_FIXED_PAIRS = frozenset(tuple(pair.split()) for pair in (
    "навряд чи|хіба що|тому що|так що|хіба ні|все ж|усе ж|як би|що б|ось тут|так само|до того|час від|поки що|"
    "мало не|ледь не|все одно|усе одно").split("|"))


@dataclass(frozen=True)
class Box:
    """One window a line must fit: ``warn`` is the width lines are laid out to, ``max`` the width still accepted."""
    measure: Callable[[str], int]
    warn: int
    max: int


Rules = Dict[str, Any]
Words = List[str]


def _plain(text: str) -> str:
    return _TAG.sub("", text)


def _ending(word: str) -> str:
    return _plain(word).rstrip(_CLOSERS)


def _same(line: str) -> str:
    return line


def split_words(text: str, measure_as: Callable[[str], str] = _same) -> Words:
    """The words of ``text``; a tag stays in its word, a dash or "..." on its own goes with the word before."""
    words: Words = []
    tokens = _WORD.findall(text)
    for word, after in zip(tokens, tokens[1:] + [""]):
        label = not _plain(word) and after.startswith(("—", "–"))    # "button — what it does" starts its own word
        if words and not label and not any(c.isalnum() for c in _plain(measure_as(word))):
            words[-1] += " " + word
        else:
            words.append(word)
    return words


def _join(lines: Sequence[str]) -> str:
    """One paragraph; a compound broken at its hyphen ("нікчемі- / батькові") is joined without a space."""
    text = lines[0]
    for line in lines[1:]:
        if re.search(r"[^\W\d_]-$", _plain(text).rstrip()) and not _plain(lines[0]).startswith("-"):
            text = text.rstrip() + line.lstrip()
        else:
            text += " " + line
    return text


def _line_faults(words: Words, previous: Optional[str], is_last: bool) -> List[str]:
    """Reading faults of one line; ``previous`` is the plain text of the line above."""
    faults = []
    first, last = _plain(words[0]).strip(), _ending(words[-1])
    sentence = tuple(_SENTENCE_END)
    pause = sentence + tuple(_SOFT_END)
    if not is_last and last and last[-1] not in _SENTENCE_END + _SOFT_END and last.strip('«"„“(').casefold() in HANGING_WORDS:
        faults.append("hanging word")
    if (first.startswith(("—", "–")) and previous is not None and not previous.endswith(sentence)
            and not _LABEL.match(words[0])):
        faults.append("leading dash")
    if first.strip(".,!?…").casefold() in ("б", "би", "ж", "же"):
        faults.append("leading particle")
    if len(words) > 1:
        if not is_last and _ending(words[-2]).endswith(sentence) and not last.endswith(sentence):
            faults.append("sentence starts at line end")
        if previous is not None and not previous.endswith(pause) and _ending(words[0]).endswith(sentence):
            faults.append("last word of a sentence moved down")
    elif len(words[0].split()) == 1:
        starts = previous is None or previous.endswith(sentence)
        if not (starts and last.endswith(sentence)):
            faults.append("lone word")
    return faults


def _faults(lines: List[Words]) -> List[str]:
    found: List[str] = []
    previous = None
    for index, words in enumerate(lines):
        found += _line_faults(words, previous, index == len(lines) - 1)
        previous = _plain(" ".join(words)).rstrip(_CLOSERS)
    return found


def _break_cost(words: Words, next_word: str) -> float:
    """How awkward the break after ``words`` is: free after a sentence, cheap after a comma."""
    end = _ending(words[-1])
    if end[-1:] in _SENTENCE_END:
        return 0.0
    if end[-1:] in _SOFT_END:
        return 0.15
    cost = 0.5
    if _plain(next_word).strip('«"„“(').casefold() in _JOINERS:
        cost -= 0.1         # a clause or the second of a pair starts here
    if end.strip('«"„“(').casefold() in _WEAK_ENDS:
        cost += 0.4
    if len(words) > 1 and end[:1].isupper() and _plain(next_word)[:1].isupper():
        cost += 0.6         # a two-word name
    if (end.casefold(), _plain(next_word).strip(".,!?…").casefold()) in _FIXED_PAIRS:
        cost += 0.8
    following = _plain(next_word).strip(".,!?…:;«»\"()")
    if len(following) > 1 and following.isascii() and following.isupper():
        cost += 0.6         # "карта SD", "кнопку POWER": the name keeps with its noun
    if _ending(next_word)[-1:] in _SENTENCE_END:
        cost += 0.3
    return cost


def _breaks_without(lines: List[Words], marks: str) -> int:
    """Breaks that are not after one of ``marks``."""
    return sum(1 for words in lines[:-1] if _ending(words[-1])[-1:] not in marks)


def _stops(lines: List[Words]) -> Set[int]:
    """The breaks after a sentence, each as the number of words before it."""
    found, count = set(), 0
    for words in lines[:-1]:
        count += len(words)
        if _ending(words[-1])[-1:] in _SENTENCE_END:
            found.add(count)
    return found


def _too_wide(line: str, boxes: Sequence[Box]) -> int:
    """How far ``line`` is past the widest accepted width of its windows; 0 when it fits them all."""
    return max(0, max(box.measure(line.rstrip()) - box.max for box in boxes))


def _best_layout(words: Words, boxes: Sequence[Box], max_lines: int, hard: bool = False,
                 keep: Set[int] = frozenset()) -> Optional[List[Words]]:
    """The layout with the fewest faults, then the fewest lines, then the most even one; None when nothing fits.
    No line runs over a break in ``keep``."""
    n = len(words)
    fits = [[False] * (n + 1) for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n + 1):
            line = " ".join(words[i:j])
            fits[i][j] = (not any(i < stop < j for stop in keep)
                          and all(box.measure(line) <= (box.max if hard or j == i + 1 else box.warn) for box in boxes))
            if not fits[i][j]:
                break
    measure, warn = boxes[0].measure, boxes[0].warn
    total = measure(" ".join(words))
    found = []
    for count in range(1, max_lines + 1):
        best: Dict[int, Tuple[int, float, List[Words]]] = {0: (0, 0.0, [])}
        for index in range(count):
            last = index == count - 1
            step: Dict[int, Tuple[int, float, List[Words]]] = {}
            for i, (faults, soft, lines) in best.items():
                previous = _plain(" ".join(lines[-1])).rstrip(_CLOSERS) if lines else None
                for j in range(i + 1, n + 1):
                    if not fits[i][j]:
                        break
                    if last != (j == n):
                        continue
                    chunk = words[i:j]
                    cost = ((measure(" ".join(chunk)) - total / count) / warn) ** 2
                    if not last:
                        cost += _break_cost(chunk, words[j])
                    candidate = (faults + len(_line_faults(chunk, previous, last)), soft + cost, lines + [chunk])
                    if j not in step or candidate[:2] < step[j][:2]:
                        step[j] = candidate
            best = step
        if n in best:
            faults, soft, lines = best[n]
            found.append((faults, count, soft, lines))
    return min(found, key=lambda item: item[:3])[3] if found else None


def _has_title(source_lines: Sequence[str]) -> bool:
    """A header in the source page: two spaces inside a line, or a Title Case line with no punctuation."""
    # A removed tag would leave two spaces behind, so a tag stands as one mark here.
    if any("  " in _TAG.sub("·", line).strip() for line in source_lines):
        return True
    bare = [_plain(line).strip() for line in source_lines]
    for line, after in zip(bare, bare[1:]):
        longer = [word for word in re.findall(r"[A-Za-z][A-Za-z'’-]*", line) if len(word) > 3]
        if (line[:1].isupper() and line[-1] not in _SENTENCE_END + _SOFT_END and after[:1].isupper() and longer
                and all(word[0].isupper() for word in longer)):
            return True
    return False


def _is_list(lines: Sequence[str], box: Box) -> bool:
    """A list, a header or a two-speaker page: its breaks carry meaning."""
    bare = [_plain(line).strip() for line in lines]
    if sum(1 for line in bare if line.startswith(("—", "–", "-", "•", "*", "»"))) >= 2:
        return True
    if sum(1 for line in bare if line.lstrip('"«').startswith(("...", "…"))) >= 2:     # stuttering speech
        return True
    if sum(1 for line in bare if re.match(r"^[^.!?…:]{1,30}:(\s|$)", line)) >= 2:
        return True
    return any(line and line[-1] not in _SENTENCE_END + _SOFT_END + ')»"' and after[:1].isupper()
               and box.measure(raw) < box.warn * 0.5 for line, after, raw in zip(bare, bare[1:], lines))


def _unbroken_runs(body: Sequence[str], hard_break: Optional[str]) -> List[List[str]]:
    """The page cut where a line break touches a tag that needs it (a pause): those breaks stay."""
    runs = [[body[0]]]
    tags = rf"(?:{ANY_TAG_PATTERN_STR}|\s)*"
    for before, line in zip(body, body[1:]):
        around = re.search(tags + "$", before).group() + "\n" + re.match(tags, line).group()
        if hard_break and re.search(hard_break, around):
            runs.append([])
        runs[-1].append(line)
    return runs


def _rebreak(run: List[str], boxes: Sequence[Box], page_lines: int, max_lines: int,
             measure_as: Callable[[str], str]) -> Tuple[List[str], List[str]]:
    """(lines, why) of one unbroken run: a better break, or the run as it is with an empty ``why``."""
    too_wide = any(_too_wide(line, boxes) for line in run)
    if len(run) < 2 and not too_wide:
        return run, []
    words = split_words(_join(run), measure_as)
    current = [split_words(line, measure_as) for line in run]
    if too_wide:
        best = _best_layout(words, boxes, max_lines) or _best_layout(words, boxes, max_lines, hard=True)
        return ([" ".join(line) for line in best], ["too wide"]) if best else (run, [])
    best = _best_layout(words, boxes, len(run))
    if best is None:
        return run, []
    # A break after a sentence is not given up for a line less when that splits another sentence.
    stops = _stops(current)
    if _breaks_without(best, _SENTENCE_END) and stops - _stops(best) and sum(map(len, current)) == len(words):
        whole = _best_layout(words, boxes, len(run), keep=stops)
        if whole and len(_faults(whole)) <= len(_faults(best)):
            best = whole
    before, after = _faults(current), _faults(best)
    punctuation = _SENTENCE_END + _SOFT_END
    mid_phrase, was = _breaks_without(best, punctuation), _breaks_without(current, punctuation)
    shorter = (len(after) <= len(before) and len(best) < len(current) and (page_lines >= 3 or "lone word" in before)
               and (mid_phrase < was or mid_phrase == 0))
    if not (shorter or len(after) < len(before)):
        return run, []
    new = [" ".join(line) for line in best]
    return (new, before or ["shorter"]) if new != run else (run, [])


def _tidy(lines: List[str], page: str, glue_left: Optional[str]) -> List[str]:
    """No new space where a line break next to a tag was taken away."""
    tidy = []
    for line in lines:
        if glue_left:
            line = re.sub(rf" ((?:{glue_left})+) ", lambda m: m.group(0) if m.group(0) in page else m.group(1) + " ", line)
        start = re.match(rf"((?:{ANY_TAG_PATTERN_STR})+) ", line)
        if start and start.group(0) not in page:
            line = start.group(1) + line[start.end():]
        tidy.append(line)
    return tidy


def _page_spans(lines: Sequence[str], lines_per_page: Optional[int],
                page_break: Optional[str] = None) -> List[Tuple[int, int]]:
    """``(start, end)`` of every page: the game's boxes when ``page_break`` marks the line that ends one, else
    fixed pages of ``lines_per_page`` lines, else runs between blank lines."""
    if page_break:
        spans, start = [], 0
        for index, line in enumerate(lines):
            if start == index and not line.strip():
                start = index + 1        # empty lines between two boxes belong to neither
            elif re.search(page_break, line):
                spans.append((start, index + 1))
                start = index + 1
        return spans + ([(start, len(lines))] if start < len(lines) else [])
    if lines_per_page:
        return [(i, min(i + lines_per_page, len(lines))) for i in range(0, len(lines), lines_per_page)]
    spans, start = [], 0
    for index, line in enumerate(lines):
        if not line.strip():
            spans += [(start, index)] if index > start else []
            start = index + 1
    return spans + ([(start, len(lines))] if start < len(lines) else [])


def reflow_text(text: str, source: str, lines_per_page: Optional[int], boxes: Sequence[Box],
                options: Rules) -> Tuple[str, List[Dict[str, Any]]]:
    """``(new text, report)``. ``options`` are the plugin's (``BaseGameRules.get_reflow_rules``).

    The report has one entry per page that changed (``lines``: before and after, ``why``), that was left alone on
    purpose (``kept``: why) or that still has a line wider than the window (``too_wide``: pixels past the limit).
    Words, tags and the number of pages never change.
    """
    lines = text.split("\n")
    out = list(lines)
    original = source.split("\n")
    page_break, prefix = options.get("page_break"), options.get("line_prefix")
    source_pages = [original[a:b] for a, b in _page_spans(original, lines_per_page, page_break)]
    measure_as = options.get("measure_as") or _same
    spans = _page_spans(lines, lines_per_page, page_break)
    if page_break and len(source_pages) != len(spans):
        source_pages = []                   # other boxes than the original's: none can be paired
    if options.get("warn_width"):
        boxes = [replace(box, warn=min(box.warn, options["warn_width"])) for box in boxes]
    report: List[Dict[str, Any]] = []
    for number, (start, end) in reversed(list(enumerate(spans))):     # from the end: a page may change its length
        page = lines[start:end]
        body = list(page)
        while body and not body[-1].strip():
            body.pop()
        if not body:
            continue
        english = source_pages[number] if number < len(source_pages) else []
        whole = "\n".join(page)
        mark, mixed = "", False
        if prefix:                          # a tag that opens every line: laid out without it, then put back
            starts = [re.match(prefix, line) for line in body]
            if all(starts) and len({found.group() for found in starts}) == 1:
                mark = starts[0].group()
                body = [line[len(mark):] for line in body]
            mixed = any(re.search(prefix, line) for line in body)
        head: List[str] = []
        if options.get("keep_first_line") and len(body) > 1 and _ending(body[0]).endswith(("!", ".")):
            head, body = body[:1], body[1:]
        skip = options.get("skip_page")
        kept = skip(whole) if skip else None
        if not kept and mixed:
            kept = "lines start differently"
        if not kept and any(not _plain(line).strip() for line in body):
            kept = "blank line inside the page"
        if not kept and len(body) > 1 and (_is_list(body, boxes[0]) or _has_title(english)):
            kept = "list or header"
        new, why = list(body), []
        if not kept:
            room = len(body)
            if options.get("grow") and lines_per_page:
                room = lines_per_page - len(head)
            elif english:
                room = max(len(body), len([line for line in english if line.strip()]) - len(head))
            spare = max(0, room - len(body))
            new = []
            for run in _unbroken_runs(body, options.get("hard_break")):
                part, reasons = _rebreak(run, boxes, len(body), len(run) + spare, measure_as)
                spare -= max(0, len(part) - len(run))
                new += part
                why += reasons
        entry: Dict[str, Any] = {"page": number + 1}
        if why and new != body:
            new = _tidy(new, whole, options.get("glue_left"))
            result = [mark + line for line in head + new]
            padding = len(page) - len(head) - len(body)              # the page's own empty lines
            if lines_per_page and not page_break and number < len(spans) - 1:
                padding = len(page) - len(result)                    # the next page must start where it did
            out[start:end] = result + [""] * max(0, padding)
            entry.update(lines=[len(head) + len(body), len(result)], why=why)
        if kept and len(body) > 1:
            entry["kept"] = kept
        wide = max(_too_wide(line, boxes) for line in head + new)
        if wide:
            entry.update(too_wide=wide, kept=kept or "no break fits")
        if len(entry) > 1:
            report.append(entry)
    return "\n".join(out), report[::-1]
