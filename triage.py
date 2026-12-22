"""Offline triage. Only complete, recognised requests can reach a factual reply."""
import re
from collections import defaultdict
from datetime import date, datetime, timedelta

TICKET = re.compile(r"\bsr[ -]?(\d+)\b", re.I)
# Consume ticket references first so a nearby phone cannot absorb their digits.
SENSITIVE = re.compile(r"(?P<ticket>\bsr[ -]?\d{1,9}\b)|"
                       r"(?<!\d)(?P<mobile>(?:\+?91|0)(?:[ \t.-]*\d){10})(?!\d)|"
                       r"(?P<identity>(?<!\d)\d(?:[ \t.-]*\d){11}(?!\d))|"
                       r"(?<!\d)\d(?:[ \t.-]*\d){9}(?!\d)", re.I)
SIGNATURE = "Kelvin Home Appliances support"
PRIORITIES = ("urgent", "high", "normal")


def mask(text):
    def redact(match):
        if match["ticket"]:
            return match[0]
        return "[ID removed]" if match["identity"] else "[phone removed]"
    return SENSITIVE.sub(redact, text)


def plain_question(subject, body):
    """Match the entire request, including the subject, to reject extra asks."""
    def clean(text):
        text = TICKET.sub(" ref ", text.lower())
        return " ".join(re.sub(r"[.,?!:;-]", " ", text).split())

    title = re.sub(r"^(?:re )+", "", clean(subject))
    question = re.sub(r"^(?:hi |hello |dear team )", "", clean(body))
    question = question.removesuffix(" thanks")
    allowed = (
        r"(?:ticket |my service )?ref(?: again)?",
        r"(?:status|update)(?: please| update needed| of my service request)?",
        r"(?:service request|technician visit|service date|service|visit date)(?: status)?",
        r"when will my service happen|technician kab aayega",
        r"(?:please )?(?:(?:could|can) you share |what is )?(?:the )?(?:status|any update)"
        r"(?:(?: of| on| for)? (?:ticket )?ref)?(?: please)?",
        r"(?:ticket )?ref (?:status|any update)(?: please)?"
        r"(?: booked on (?:mon|tues|wednes|thurs|fri|satur|sun)day)?",
        r"(?:(?:ticket )?ref )?(?:please confirm the date|when is (?:the|my) (?:service )?visit)",
        r"(?:my service )?ref (?:again )?is it (?:confirmed for )?tomorrow(?: or not)?",
        r"(?:(?:could|can) you tell me )?when (?:ref is|is ref) scheduled(?: i need to take leave from work)?",
        r"ref kab (?:hoga|aayega)(?: please batao)?",
        r"(?:bhaiya )?(?:mera (?:fridge )?repair ka )?ticket ref hai (?:technician )?kab (?:aayega|hoga)"
        r"(?: kal se wait kar rahe hain)?",
    )
    def known(line):
        return any(re.fullmatch(pattern, line) for pattern in allowed)

    return (not title or known(title)) and (not question or known(question)) and bool(
        re.search(r"\b(status|update|when|date|tomorrow|kab)\b", title + " " + question))


def visit_label(day):
    return f"{day:%A}, {day.day} {day:%b %Y}"


def make_draft(record, hindi, repeat):
    greeting = "Namaste," if hindi else "Hello,"
    apology = "Intezaar ke liye maaf kijiye. " if hindi else "Sorry for the wait. "
    if not record:
        body = ('Kripya poora ticket number bhejein. "SR-" ke baad paanch ank hote hain.' if hindi else
                'Could you please share the full service ticket number? Ticket numbers start with "SR-" followed by five digits.')
    else:
        ref = f"ticket {record['ticket']} ({record['product']})"
        if record["status"] == "awaiting_part":
            body = (f"Aapke {ref} ke liye part ka intezaar hai. Abhi visit ki date tay nahi hui hai." if hindi else
                    f"We’re waiting for a part for {ref}. No visit date has been set yet.")
        else:
            when = f"{visit_label(date.fromisoformat(record['visit_date']))}, {record['slot']}"
            body = (f"Aapki service visit {ref} ke liye {when} par scheduled hai." if hindi else
                    f"Your service visit for {ref} is scheduled for {when}.")
    return f"{greeting}\n\n{apology if repeat else ''}{body}\n\n{SIGNATURE}"


def check_draft(draft, record):
    """Only complete templates with the record's exact facts are allowed."""
    hindi = draft.startswith("Namaste,")
    if not any(draft == make_draft(record, hindi, repeat) for repeat in (False, True)):
        raise ValueError("Draft does not match the ticket record")


def classify(message, tickets, record, snapshot):
    subject, body = message["subject"], message["body"]
    text = (subject + "\n" + body).lower()

    def person(reason, step, priority="normal"):
        return "person", priority, reason, step

    def draft(reason):
        return "draft", "normal", reason, "Review the suggested reply."

    if re.search(r"\b(burn|smok|shock|spark|fire|gas|flame|electrocut|short[ -]circuit|overheat|"
                 r"dhuan\b|current\s+lag\b|aag\s+lag\b|jalne\s+ki\s+smell\b)", text):
        return person("Possible safety hazard.", "Call now. Tell them to keep it unplugged and not use it.", "urgent")
    if "[ID removed]" in mask(text) or "aadhaar" in text:
        return person("Sensitive identity information.",
                      "Do not forward it. Remove it from the mailbox per policy and check why a technician asked for Aadhaar.", "high")
    closed_fault = record and record["status"] == "closed" and re.search(
        r"leak|fault|broken|not working|not fixed|stopped working", text)
    if closed_fault or re.search(r"consumer (forum|court)|\blegal\b|lawyer|lawsuit|\bsue\b|third visit|twice|"
                 r"(?:repeat\w*|failed) repair|repair failed|multiple (?:visits|repairs)|"
                 r"(leak\w*|fault\w*|broken|failed|stopped working) again|still (broken|not working)", text):
        reason = "Legal escalation or repeated repair failure."
        step = "Call the customer and escalate the repair history to a supervisor."
        if closed_fault:
            reason = "Ticket closed, but the customer reports a live fault."
            step = "Reopen the ticket. " + step
        return person(reason, step, "urgent")
    if re.search(r"\b(rude|cash|bribe|misconduct|abuse|abusive|behaviou?r|harass\w*)\b|asked for ₹", text):
        return person("Staff conduct or cash demand.", "Call the customer. Escalate to the service manager and verify any charges.", "urgent")
    if not tickets and not re.search(r"\bkh-\d+\b", text):
        if "invoice" in text and re.search(r"overdue|payment reminder|arrange payment", text):
            return "not_support", "normal", "Supplier invoice.", "Route to Accounts. Verify the supplier before payment."
        if re.search(r"partnership|sales pitch|book a demo|cut your ticket volume", text):
            return "not_support", "normal", "Sales pitch.", "File with sales enquiries. No reply."
    today = datetime.fromisoformat(message["received"]).date()
    status = record["status"] if record else None
    if "cancel" in text:
        deadline = "to check for a booking"
        priority = "normal"
        if status == "scheduled" and record.get("visit_date"):
            deadline = f"before the booked visit on {record['visit_date']} {record.get('slot') or ''}"
            if record["visit_date"] in (today.isoformat(), (today + timedelta(days=1)).isoformat()):
                priority = "high"
        return person("This queue cannot change tickets.", f"Contact dispatch {deadline} and confirm cancellation.", priority)
    if re.search(r"refund|money back", text):
        return person("The export has no orders or refunds.", "Check the return and refund in the order system.")
    if re.search(r"\bbook(ing)?\b|install", text):
        return person("No booking process on file.", "Ask the service desk how to arrange the requested visit.")
    if len(tickets) != 1:
        return person("Missing or multiple ticket numbers.", "Confirm which ticket the customer means.")
    plain = plain_question(subject, body)
    valid_number = bool(re.fullmatch(r"SR-[0-9]{5}", tickets[0]))
    if not valid_number and plain:
        return draft("Ticket number has the wrong length.")
    if valid_number and not record:
        return person("Ticket absent from this export. It may be newer.", "Look it up in the live service system, then reply to the customer.")
    if status == "scheduled" and record.get("visit_date") == today.isoformat():
        return person(f"Visit today. The {snapshot} export cannot locate the technician.",
                      f"Call dispatch now for a live update on the {record.get('slot') or 'booked'} slot and contact the customer.", "urgent")
    if not plain:
        return person("Request goes beyond a recognised status question.", "Review the full message and check the live ticket.")
    if status == "awaiting_part" and not (record.get("visit_date") or record.get("slot")):
        return draft("Waiting for a part.")
    if status == "scheduled" and record.get("visit_date"):
        try:
            day = date.fromisoformat(record["visit_date"])
        except ValueError:
            return person("Invalid visit date.", "Confirm the visit with dispatch.")
        if day < today:
            return person("The booked visit has passed.", "Check with dispatch whether the visit took place.")
        slot = record.get("slot")
        clock = r"(?:[01]\d|2[0-3]):[0-5]\d"
        if slot and re.fullmatch(f"{clock}-{clock}", slot) and slot[:5] < slot[6:]:
            return draft("The ticket record shows a scheduled visit.")
    steps = {"unassigned": "Assign a technician, then reply with the visit date.",
             "closed": "Check the closure with the customer.",
             "awaiting_documents": "Check which documents are needed."}
    return person("No scheduled visit to share.", steps.get(status, "Verify the status and visit details live."))


def triage(data: dict) -> list:
    export = data["open_tickets_export"]
    snapshot = datetime.fromisoformat(export["exported_at"]).strftime("%H:%M")
    records = {row["ticket"]: row for row in export["tickets"]}
    results, cases = [], defaultdict(list)
    for msg in data["inbox"]:
        text = msg["subject"] + "\n" + msg["body"]
        tickets = sorted({"SR-" + n for n in TICKET.findall(mask(text))})
        ticket = tickets[0] if len(tickets) == 1 else None
        record = records.get(ticket)
        hindi = bool(re.search(r"\b(kab|hoga|aayega|batao|hai|mera|bhaiya)\b", text, re.I))
        lane, priority, reason, step = classify(msg, tickets, record, snapshot)
        result = dict(id=msg["id"], received=msg["received"], subject=mask(msg["subject"]),
                      body=mask(msg["body"]), ticket=ticket, record=record, lane=lane,
                      priority=priority, reason=reason, next_step=step, draft=None, multiple_tickets=len(tickets) > 1,
                      language="Hinglish" if hindi else "English")
        results.append(result)
        cases[ticket or msg["id"]].append(result)

    for group in cases.values():
        group.sort(key=lambda r: datetime.fromisoformat(r["received"]))
        latest = group[-1]
        lead = min(group, key=lambda r: (PRIORITIES.index(r["priority"]), r["lane"] != "person"))
        lane, priority, reason, step = (lead[k] for k in ("lane", "priority", "reason", "next_step"))
        if lane == "person":
            step = " ".join(dict.fromkeys([step] + [r["next_step"] for r in group if r["lane"] == "person"]))
        elif len({r["lane"] for r in group}) > 1:
            lane, reason, step = "person", "Different requests on one ticket.", "Review all messages together."
        if len(group) >= 3:
            if lane != "person":
                step = "Contact the customer and review all messages together."
            lane, priority, reason = "person", "urgent", f"{len(group)} messages on one ticket. {reason}"
        for row in group:
            if "[phone removed]" in row["subject"] or "[phone removed]" in row["body"]:
                step += f" The phone number is in the original email ({row['id']})."
        for row in group:
            row.update(case_id=latest["id"], handled_with=None if row is latest else latest["id"],
                       lane=lane, priority=priority, reason=reason, next_step=step)
        if lane == "draft":
            latest["draft"] = make_draft(latest["record"], latest["language"] == "Hinglish", len(group) == 2)
            check_draft(latest["draft"], latest["record"])
    return results
