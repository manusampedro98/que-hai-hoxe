"""Separate the activity from booking instructions in the official plain text."""

import re


# Only affirmative statements about mandatory advance booking confirm it in prose.
REQUIRED = re.compile(
    r"^(?:(?:é|es|será) (?:necesari[oa]|obligatori[oa]|obrigatori[oa]) "
    r"(?:(?:facer|hacer|realizar) )?(?:(?:a|la|unha|una) )?(?:inscri|reserv)"
    r"|(?:se (?:requiere|requere)|requírese|precísase) (?:inscri|reserv)"
    r"|(?:inscrición|inscripción|reserva)(?: previa)? (?:obrigatoria|obligatoria))",
    re.I,
)
BOOKING = re.compile(
    r"\binscri[cp]|\binscrib|\b(?:rerservar|reservar|resérvase|reservas? previas?)\b"
    r"|\b(?:prazas?|plazas?) por (?:chamada|llamada|reserva|persoa|persona)"
    r"|^(?:por tel[eé]fono|presencialmente|a trav[eé]s d[eo]l? formulario)\b",
    re.I,
)
BOILERPLATE = re.compile(r"^(?:en colaboraci[oó]n |organiza\s*:|colabora\s*:)", re.I)
LOGISTICS = re.compile(
    r"^(?:(?:d[uú]as|dos|tres|\d+) sesi[oó]n(?:s|es)?\s*:|"
    r"(?:duraci[oó]n|idad[e]?|horarios?|aforo|pre[cz]o|precio)\s*:|"
    r"a partir de \d+ (?:anos|años)|entrada (?:libre|de balde)|inscri[cp]|reservas?\s*:)",
    re.I,
)
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡*])")


def excerpt(text, limit):
    if len(text) <= limit:
        return text
    prefix = text[:limit - 1].rsplit(" ", 1)[0].rstrip(",;: ")
    return prefix + "…"


def activity_summary(description, title):
    short_lead = None
    for paragraph in (description or "").splitlines():
        if (not paragraph.strip() or paragraph.casefold() == title.casefold()
                or BOILERPLATE.match(paragraph) or LOGISTICS.match(paragraph)):
            continue
        sentence = SENTENCE.split(paragraph, maxsplit=1)[0]
        # A long credit after the activity can be left to the detail page.
        lead = re.split(r"\s+(?:impartid[oa]s?|organizada|organizado) por\b", sentence, maxsplit=1, flags=re.I)[0]
        summary = excerpt(lead if len(lead) >= 35 else sentence, 180)
        if len(summary.split()) >= 5:
            return summary
        short_lead = short_lead or summary
    return short_lead


def activity_fields(title, intro, body, audience, tagged):
    paragraphs = list(dict.fromkeys(
        " ".join(line.split()) for text in (intro, body) if text
        for line in text.splitlines() if line.strip() and line.strip().casefold() != title.casefold()
    ))
    sentences = [s for paragraph in paragraphs for s in SENTENCE.split(paragraph)]
    required = tagged or any(
        REQUIRED.match(s.lstrip("*•- ")) and not re.search(r"\b(?:excepto|salvo|só para|solo para|se queres|si deseas)\b", s, re.I)
        for s in sentences
    )
    notes, details = [], []
    for paragraph in paragraphs:
        activity = []
        for sentence in SENTENCE.split(paragraph):
            if required and BOOKING.search(sentence):
                notes.append(sentence)
            else:
                activity.append(sentence)
        if activity:
            details.append(" ".join(activity))
    description = "\n\n".join(details) or None
    return dict(description=description, summary=activity_summary(description, title),
                audience=audience, registration_required=True if required else None,
                registration_note=excerpt("\n".join(notes), 2000) if notes else None)
