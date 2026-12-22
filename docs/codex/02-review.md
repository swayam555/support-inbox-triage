# Prompt 2: review feedback

I ran it, read the code and opened the page. The lanes are right for all 24. Fix these, keep the code small, do not touch CLIENT_NOTE.md, no git commands:

1. PRIVACY BUG: a hyphenated Aadhaar (4521-8890-1234) is not masked or detected; nor is 09000011223 (leading 0). Mask IDs with space, hyphen
   or dot separators, and Indian phones with +91, 91 or 0 prefix and the same separators. Ticket numbers must survive. Test each form.
2. Masked phone + "Call the customer" leaves the agent stuck. When a phone was removed, add to the next step: "The phone number is in the original email (m03)."
3. A cancellation with a visit booked today or the next day is time-critical: priority high, or a technician makes a wasted trip.
4. Drafts are too curt and do not say which ticket. English: "Hello,\n\nYour service visit for ticket SR-40087 (Split AC) is scheduled for Saturday,
   12 Dec 2026, 14:00-17:00.\n\nKelvin Home Appliances support". Same idea for awaiting part and Hinglish ("Namaste,"). Where the case has two messages, the apology comes after
   the greeting. The wrong-ticket-number reply says ticket numbers look like "SR-" followed by five digits, and quotes nothing from the record.
   check_draft must allow only the exact record ticket, product, date and slot.
5. Reasons say "confirmed"; the export only says "scheduled". Say "The ticket record shows a scheduled visit."
6. More useful next steps: unassigned -> assign a technician, then reply with the date; same-day visit -> mention the booked slot; staff conduct -> also call the customer;
   closed ticket + live fault -> reopen the ticket; not in export -> look up live, then reply.
7. Page: drop the separate Edited button. One "Approve" button records "Edited" automatically if the text differs from the original, else "Approved".
   Remove the "Check the reply before approving." line under the customer's message. "No single ticket" -> "No ticket number" (or "Several ticket numbers").
   Not-support cards also need Done / Wrong lane: a customer misfiled there is the mistake nobody would notice.
8. Keep test_triage.py passing and add tests for 1, 3 and the drafts in 4. Run tests and run.py.
