# Form setup

Create separate forms for Roman Urdu and Hinglish (Hindi-English, not Urdu); include the corresponding writer brief in each description. Disable email collection and sign-in requirements. Do not ask for names. Before sharing, the owner generates unique random four-character uppercase alphanumeric codes and privately assigns one to each volunteer; track assignments without names. Writers reuse their code across submissions and languages. Do not use initials or birth dates. If a code collides, assign a new one before collecting.

Use the exact question titles below: they are CSV headers. All scenario questions are paragraph fields, optional; writers can skip any. Add each situation from the matching numbered item in the brief as that question's description, without example messages. To contribute a second mood, submit a second response with the same writer_id and only those scenarios filled.

1. `writer_id` — short answer, required; response validation: regular expression `^[A-Za-z0-9]{4}$`. Enter the assigned random code, never a name.
2. `region` — short answer, optional: city only, no address.
3. `scenario_1` — paragraph: situation 1 in the brief.
4. `scenario_2` — paragraph: situation 2.
5. `scenario_3` — paragraph: situation 3.
6. `scenario_4` — paragraph: situation 4.
7. `scenario_5` — paragraph: situation 5.
8. `scenario_6` — paragraph: situation 6.
9. `scenario_7` — paragraph: situation 7.
10. `scenario_8` — paragraph: situation 8.
11. `scenario_9` — paragraph: situation 9.
12. `scenario_10` — paragraph: situation 10.
13. `scenario_11` — paragraph: situation 11.
14. `scenario_12` — paragraph: situation 12.
15. `scenario_13` — paragraph: situation 13.
16. `scenario_14` — paragraph: situation 14.
17. `scenario_15` — paragraph: situation 15.
18. `free_response` — paragraph, optional: another situation of your choice, written in your own words.

In Responses, open the linked Google Sheet and choose File → Download → Comma-separated values (.csv), or use the form's Responses menu to download CSV. Keep the raw export private and out of git. Run `python data/clean.py --in <export.csv> --lang ur --out data/human/ur/messages.jsonl` (use `hi` and `data/human/hi/messages.jsonl` for Hinglish). The cleaner accepts the automatic `Timestamp` column, treating a timezone-free timestamp as Karachi local time; set the Sheet timezone accordingly. Missing timestamps use `1970-01-01T00:00:00+05:00` as an unknown-time sentinel. City is retained in the CSV, not the contracted JSONL. Free responses are counted but require separate human review and scenario assignment before ingestion; no intent is inferred for them. Results carry provisional scenario-derived intent and default urgency, not gold labels. Review for residual personal information before use; automated detection cannot guarantee removal of every format. Do not commit raw exports.
