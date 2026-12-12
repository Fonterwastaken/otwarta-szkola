# Skedio 1.1 — visual review and pilot script

## Preview only
No real personal data. Public code is not yet a licensed open-source release. No claim of official MEN compatibility or independent security audit.

## 20-minute school demonstration
1. 0–3 min: open the public URL on a phone, choose teacher. Explain isolated synthetic workspace and reset.
2. 3–8 min: teacher opens a lesson, enters a topic and attendance, adds a grade. Ask the teacher to complete the task without instructions; record time and wrong turns.
3. 8–11 min: switch to student and parent, locate the grade, find timetable and submit a synthetic request.
4. 11–15 min: director views substitutions and generates a plan; secretary opens a request and document.
5. 15–20 min: ask which daily task is most painful, how they currently perform it, and whether they would test a second session. Record observed actions, not compliments.

## QA gate
Desktop 1440, tablet 768, phones 320/360/390/430. All six roles, keyboard navigation, large text, light/dark, iOS Safari and Android Chrome on actual devices. Check dialog close/save, visible role selector, bottom menu, no clipped controls, local scrolling of wide operational tables, readable grade rows, slow network, expired session and demo reset. No automated test substitutes for human visual review or independent security review.

Feedback: public GitHub issue link in landing and demo settings. No real student data or personal screenshots in public issues. Record role, route, expected/actual, device and reproduction steps; avoid personal details.

## Release
Merge only after all existing CI checks and expanded responsive tests pass. Render is configured for deployment after green main CI. Confirm the live URL and smoke test. Roll back via revert if required. 
