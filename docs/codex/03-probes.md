# Prompt 3: gaps found by probing with unseen messages

Two gaps. Fix only these in triage.py, with a test for each. No other changes, no git commands, do not touch the .md files.

1. "Is the partnership warranty valid? SR-40087 not cooling" and "payment reminder came to me as customer SR-40087, invoice overdue" are filed as
   not_support. A message that quotes a service ticket or a KH- order number must never be not_support; let it fall through to the person lane.
2. "AC se dhuan nikal raha hai", "current lag raha hai", "aag lag gayi", "jalne ki smell" are Hinglish safety reports but only get normal priority.
   They must be urgent safety cases.

Run the tests and run.py.
