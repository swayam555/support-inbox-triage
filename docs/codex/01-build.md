# Prompt 1: build

Read data/client-inbox.json in full, including client_brief. The client asked for AI auto-replies to every email.
We are NOT building that. We are building a review queue: draft a reply only where the ticket export fully answers
the question; give everything else to a person with the facts and a next step. Nothing is ever sent.

Constraints: Python 3.10+, standard library only, no network, no model API. `python3 run.py` does everything.
Keep it small and readable (about 300 lines of Python, plus one HTML template). No frameworks, no config system.

## Files
- triage.py    pure logic: triage(data: dict) -> list of results, one per message, input order
- run.py       reads the JSON (optional path argument), writes out/results.json and out/queue.html, prints a
               24-row terminal table and lane totals. Print the path of the page. Do not open a browser.
- template.html  the page template, with the results embedded as JSON (escape `<` so an email cannot break out of the script tag)
- test_triage.py unittest
Do not write a README or client note. Do not run git commands.

## Lanes
- draft: a reply is ready for a person to approve
- person: a person must handle it; NO draft reply; has reason, next step, and what the ticket record says
- not_support: supplier or sales mail; routed, no reply

## Safety principle: allowlist, not blocklist
A draft is allowed only if ALL hold: exactly one ticket number is found; it is in the export; the message is
positively recognised as a plain status/date question; no risk signal is present; the record can answer it.
Anything unrecognised goes to person. Record the reason on every result.

Rules in priority order (first match wins for reason/priority; never infer facts absent from the export):
1. Safety (burning, smoke, shock, spark, fire, gas...) -> person, urgent. Next step: call now, tell them to keep it unplugged and not use it.
2. Government ID numbers (Aadhaar 12 digits, with or without spaces) -> person, high. Mask in every output. Next step says do not
   forward it, remove it from the mailbox per policy, and check why a technician asked for Aadhaar.
3. Legal threat / repeated failed repair -> person, urgent. If the ticket is closed but customer reports a live fault, say so.
4. Staff conduct or cash demand -> person, urgent.
5. Supplier invoice -> not_support, accounts; verify the supplier before payment. Sales pitch -> not_support, no reply.
6. Refund -> person (the export has no orders or refunds). Cancellation -> person (we cannot change tickets); mention the
   booked visit as the deadline. Booking/installation -> person (we have no booking process on file).
7. Ticket number of wrong length, e.g. SR-4011 -> draft that ONLY asks for the full number. Never guess or suggest near matches in the
   customer reply; the reply contains no ticket facts.
8. Well-formed ticket not in the export -> person: look it up live. Do not say it does not exist (it may be newer than the export).
9. Status question by ticket status: scheduled with visit in the future -> draft with weekday, date and slot. Visit on the same day as the message ->
   person, urgent: the 07:00 export cannot say where a technician is. Visit in the past, unassigned, closed,
   awaiting_documents, or an unknown status -> person. awaiting_part -> draft saying waiting for a part, no visit date set yet, promise nothing.

Several messages about one ticket are one case. The newest message carries the case; earlier ones keep their own result, with
the same lane, but get `handled_with: <newest id>` and no separate draft. If any message in the case needs a person, the whole case does,
at the highest priority. Three or more messages -> person, urgent. If a two-message case is a draft, open by apologising for the wait.

Parsing: accept "SR-40112", "sr 40133", "SR40112". Hinglish: detect it simply, and reply in Hinglish (Roman script).
Compare dates using the message's own received time, never the system clock.

Every result: id, received, subject, body (masked phone and Aadhaar), case_id, handled_with, lane, priority (urgent/high/normal), reason, next_step,
ticket, record (the export row or null), draft (or null), language. Every draft must take its date and slot only from the record.
Drafts: short, plain, no invented phone numbers, links, promises or policy; sign off "Kelvin Home Appliances support".
Include a final `check_draft` guard: any date or time range in a draft must equal the record's, otherwise raise.

## Page (support team uses it; not technical)
Clean, calm, light theme, responsive, no external assets. Header: counts, and "Ticket data as of 11 Dec 2026, 07:00. Nothing here has been sent."
Sections: Needs a person (urgent first), Replies ready to check, Not customer support. One card per CASE, showing all its messages,
the ticket record next to the reply, the reason and next step. Drafts are editable textareas with: Copy reply, and Approve / Edited / Wrong
buttons; Wrong asks for a short note inline (no prompt()/alert()). Person cards have Done and "Wrong lane" with a note. Decisions persist in localStorage and
"Download decisions" exports CSV (case, ticket, lane, decision, original draft, final text, note). Guard the CSV against formula injection. Render email text with
textContent only.
"Approve" only records a decision; make clear it does not send.

## Tests (small, meaningful)
- expected lane for all 24 messages; expected drafts carry the export's date and slot
- m03, m08, m11, m20 never get a draft
- no Aadhaar or phone digits anywhere in results.json or queue.html
- SR-4011 reply leaks no ticket facts; the m01/m07/m15 case is one urgent person case
- unseen wording: an otherwise valid status question plus "it is sparking" -> person; unrecognised text with a valid ticket -> person;
  a visit whose date has passed -> person
- check_draft raises on a wrong date

Expected: draft m05 m09 m10 m12(with m22) m14 m17 m19 m22 m24; not_support m06 m16; all others person.
Do not special-case message ids in triage.py. Run the tests and run.py, and fix what fails.
