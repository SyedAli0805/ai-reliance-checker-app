# Project context: NLP71 intermediate milestone

Use this file as background for creating the **intermediate milestone presentation**. Everything under "Decided" was agreed with the supervisor or decided by the student. Everything under "Open" is NOT decided: ask the student, never invent a value for it.

## 1. Course and project

- **Course:** Selected Topics in Data Science & Mathematical Information Retrieval (GippLab, University of Göttingen), winter 2026/27.
- **Topic:** NLP71, "How does reliance on AI impact human (safety) judgement?"
- **Student:** Syed Ali Akbar Shah (MSc Applied Computer Science). **Supervisor:** Dominik Meier (co-listed: Terry Ruas).
- **Track:** Applied (software + documentation). Grading: final software (code + 4-page documentation) 45%, presentations 25% (kick-off 5%, final 20%), project-specific milestones 30%.
- **Official topic goal:** create a controlled testing environment to evaluate how humans collaborate with AI on security tasks. Tasks: choose suitable security tasks (e.g. phishing emails), build an interactive environment with customizable AI assistance, and add a control mechanism that injects deliberate AI errors and logs human reactions.

### Deadlines
| Date | What |
|---|---|
| **14 Dec 2026, 10:00** | Submit the intermediate milestone (applied projects) |
| 15 Dec 2026 | Intermediate milestone presentation (1:1 with supervisor) |
| 27 Dec 2026, 23:59 | Exam registration in FlexNow (student's responsibility) |
| 25 Jan 2027 | Send draft of final presentation to supervisor |
| 1 Feb 2027, 10:00 | Submit final presentation in StudIP |
| 2 / 9 Feb 2027 | Final presentations (15 min + 5 min discussion) |
| 31 Mar 2027 | Submit final deliverables (code + documentation) |

## 2. What was promised for this milestone

From the student's email to the supervisor (supervisor replied that "the deliverables match my expectations"):

> the updated RQs, the study methodology (conditions, error injection, measures, stimulus selection), and the initial project layout with the planned tech stack.

## 3. Kick-off recap (17 Nov 2026) and what changed since

The kick-off presented:
- **Question:** How does the accuracy of AI advice affect phishing judgments?
- **RQ1 (kick-off):** Among users who enable AI, how does final classification accuracy differ between correct and deliberately incorrect recommendations?
- **RQ2:** How often do users agree with incorrect advice, and how does this differ between missed phishing emails and false alarms?
- **Flow:** the participant could enable or skip an email assistant. If enabled: biased or unbiased AI advice. If not: review unaided. The decision is compared with the reference label.
- **Related work:** Klingbeil et al. 2024 (people follow AI advice that conflicts with their own view), Møller et al. 2026 (no / helpful / deliberately wrong assistant), Buçinca et al. 2021 (timing of advice affects reliance; this project uses one final decision per email), Saka et al. 2025 (email-specific advice beats generic advice), Schiller et al. 2026 (context such as link inspection matters), NIST Phish Scale (Dawkins & Jacobs 2023).
- **Kick-off timeline (Gantt):** 1) select and verify dataset, 20–24 Nov; 2) build inbox, AI toggle and decision controls, 25 Nov – 15 Dec; 3) controlled advice, moderator view and export, 16–29 Dec; 4) verify workflow, prepare demo and report, 30 Dec – 12 Jan.

**Changes since the kick-off (the presentation must state these explicitly):**
1. **RQ1 broadened** after supervisor feedback: it now covers characteristics of the advice, not only its correctness, including **properties of the explanation itself** (the supervisor asked for this, e.g. bullet points vs full text, length).
2. **The AI toggle was dropped.** Every participant always sees the AI suggestion. Reason: the dataset already contains unaided judgments of 30 people per email, which serve as the no-AI reference, so the app does not need an unaided path. The "Review email unaided" branch of the kick-off flowchart no longer exists.
3. **The dataset was chosen and prepared** (see section 5).

## 4. Decided

### Research questions
- **RQ1 (updated):** Which characteristics of AI advice shape users' final phishing decisions? Characteristics: correctness, error type (missed phishing vs false alarm), whether an explanation is shown, and properties of the explanation (e.g. bullet points vs full text, length).
- **RQ2 (unchanged):** How often do users agree with incorrect advice, and how does this differ between missed phishing emails and false alarms?

### How the AI is controlled (approved by the supervisor)
- **No model is trained.** Before each session, a reproducible plan (based on a random seed) fixes which emails the participant sees and which of them get deliberately wrong advice.
- An off-the-shelf LLM only **writes the explanation** for the verdict the plan fixed. Explanations are **generated in advance**, so every error is fully controlled and logged.
- Explanation variants (bullets vs prose, short vs long, …) are produced by prompting.
- Wrong advice for a phishing email says "legitimate" (a **missed phish**); for a legitimate email it says "phishing" (a **false alarm**).
- One final decision per email (no decide-then-revise step).

### Stimulus selection (decided, partly implemented)
- **20 emails per session:** 6 easy, 7 medium, 7 hard. Kept short so participants stay attentive.
- **Phishing share varies on purpose:** the number of phishing emails is drawn at random from 5 to 15 (every value equally likely), then the session is filled randomly to match the difficulty split. Reason: a fixed 50/50 split could be noticed by participants, and a purely random draw lands near 50/50 in 84% of sessions (simulated) because the dataset itself is about half phishing. At least 25% of each type is guaranteed.
- Each participant's actual phishing share is logged as a variable for the analysis (phishing prevalence is known to affect detection).
- **At most one version of each matched pair per participant**, so participants cannot compare twin emails.
- Order shuffled; the whole selection is reproducible from the seed.

### Analysis framing
- Main comparison (fully controlled): correct vs deliberately wrong advice among the student's own participants.
- NEST-Phish unaided accuracy is a **reference baseline**, not a randomized control group (different participants, Prolific sample, different interface). Report it as "compared with published unaided accuracy".

## 5. Dataset: NEST-Phish (chosen, supervisor approved, cleaned)

- **Source:** NEST-Phish v1.0, CC BY-SA 4.0. Winokur, Treiman, Moore, Schutte, Ingram & Sanchez (2026), *Nebulon Enterprise Simulated Threats for Phishing Research (NEST-Phish)*, arXiv:2609.04474. Kaggle: emilywinokur/synthetic-email-corpus.
- Synthetic enterprise emails from a fictitious company, "Nebulon"; 17 workplace themes (finance/billing, IT security notifications, HR/payroll, …).
- **146 emails** (69 phishing, 77 legitimate), mostly in matched phishing/legitimate pairs on the same scenario.
- Six annotated phishing cues per email: link, attachment, generic greeting, urgent language, external sender, request for personal information.
- **Unaided human results:** 30 participants judged every email (4,380 answers); mean accuracy 82% overall, phishing 75% (min 30%), legitimate 89%.
- Files used: `final_email_dataset.csv` (email content) and `email_level_human_summary.csv` (difficulty and baseline). Not used for preparation: `participant_responses_anonymized.csv` (later analysis only) and `seed_dataset.csv` (40 generation seeds, not part of the final set).

### Cleaning done (script `backend/scripts/prepare_dataset.py` → `backend/data/emails.json`; 6 tests pass)
- Removed `legit81`, an exact duplicate of `legit77`, which also broke pair 81. Result: **145 emails (69 phishing, 76 legitimate), 61 complete pairs, 23 unpaired.**
- Dates converted to ISO 8601; "Attachment: …" lines moved into an attachments field; links extracted and turned back into normal addresses (`nebulon[.]com` → `nebulon.com`), to be shown as non-clickable text; line endings tidied.
- **Kept on purpose:** spelling mistakes and look-alike domains (`nebul0n.com`, `contourenergy.con`, `Updatd_…Polcies`), because they are the phishing cues.
- Original cue annotations kept as published. 11 emails where the text disagrees with an annotation (8 contain a link and 3 an attachment that is not flagged) are recorded in `annotation_notes`, not silently changed.
- **Difficulty:** equal thirds easy / medium / hard by unaided `mean_accuracy`, ranked **separately within phishing and within legitimate emails** (phishing is harder overall, so a joint ranking would make "hard" mostly phishing). Ties are broken by mean confidence (lower = harder).

| Group | n | Unaided accuracy |
|---|---|---|
| Phishing easy / medium / hard | 23 / 23 / 23 | 87–97% / 73–87% / 30–67% |
| Legitimate easy / medium / hard | 25 / 25 / 26 | 93–100% / 87–93% / 50–87% |

## 6. Project layout and tech stack (current state)

```
ai-reliance-checker-app/
├── backend/            FastAPI (Python ≥3.12, uv), pytest, ruff
│   ├── app/main.py     API (only /health so far)
│   ├── app/routers/    participant.py, admin.py (empty, planned)
│   ├── scripts/        prepare_dataset.py (done)
│   ├── data/           emails.json (generated)
│   └── tests/          test_prepare_dataset.py
├── frontend/           React + TypeScript + Vite; /api proxied to the backend
└── dataset/            raw NEST-Phish files (read only)
```
Planned components: participant inbox (email list, email view, AI suggestion panel, phishing / legitimate decision); moderator/admin view (session plans, monitoring, CSV export); per-session plan generator; pre-generated explanation store; trial logging.

## 7. Open (not decided: ask the student, do not invent)

- Error rate: share of emails per session with wrong advice (e.g. 20–30%) and the split between missed phish and false alarms.
- Exact explanation variants and how they are assigned (between or within participants).
- Measures: candidates are final decision, accuracy, agreement with the AI, response time, confidence rating, whether the explanation was opened.
- Database (SQLite suggested) and which LLM writes the explanations.
- Participant recruitment, sample size, consent/ethics procedure.
- Updated timeline: the kick-off Gantt had the inbox finished by 15 Dec; it is not built yet (only the dataset pipeline and the project skeleton exist).

## 8. Presentation guidance

- **Format:** a 1:1 milestone with the supervisor; follow the kick-off deck's style (GippLab template; footer "Shah, Syed Ali Akbar (MSc) - How does reliance on AI impact human (safety) judgement?").
- **Suggested outline:** 1) title; 2) recap and what changed since the kick-off (toggle dropped, RQ1 broadened); 3) updated RQs; 4) study design flow (session plan → email + AI advice + explanation → decision → log); 5) controlled advice / error injection; 6) dataset and why (NEST-Phish facts, cleaning); 7) stimulus selection (20 emails, 6/7/7, 5–15 phishing, one per pair, seed); 8) measures; 9) project layout and tech stack; 10) progress and updated timeline; 11) open questions for the supervisor; 12) references.
- Turn the items in section 7 into explicit questions or proposals for the supervisor; do not present them as decided.
