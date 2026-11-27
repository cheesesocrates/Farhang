# Stakeholders and Actors

## 1. Stakeholders

| Stakeholder | Interest | Influence | How we serve them |
|---|---|---|---|
| Bank / wallet / telco (paying customer) | Lower LLM cost, fewer escalations, no PII leaks, consistent answers | High | Routing, masking, measured cost per 1,000 |
| End customer (beneficiary) | Understood first time, in their own spelling; fraud handled fast | Indirect | Normalisation, CRITICAL → human |
| Support operations team | Fewer misrouted tickets; urgent cases surfaced | Medium | Urgency, review queue, insights |
| Developer integrating Farhang | Simple, typed, documented API | Medium | One endpoint, JSON contract, OpenAPI docs |
| Hackathon jury | Innovation, execution, impact, presentation (25 pts each) | High (for the event) | Live demo, frozen benchmark, honesty section |
| Team (owner + members) | Ship on time, win, learn | High | Contracts, parallel WPs, cut list |
| Data contributors (volunteers) | Their messages used fairly | Low | Writer ids, no personal data in messages |
| Dataset authors (COMI-LINGUA) | Attribution per CC BY-SA 4.0 | Medium | Cited in README and data/LICENSES.md |

## 2. Actors

Actors are roles, not people. One person can hold several roles.

| Actor | Type | Description | Main goals |
|---|---|---|---|
| **Client Application** | Primary, system | A bank or wallet support app or bot that calls the API before its own LLM | Get a structured understanding and a route for each message |
| **Demo User** | Primary, human | Jury member or team member using the web UI | See every stage of the pipeline; try messages; switch packs |
| **Reviewer** | Primary, human | Support agent or annotator working the review queue | Correct intents and spellings so the system learns |
| **Pack Author** | Primary, human | Linguist or developer adding a language | Create, tune and install a pack with zero code changes |
| **Evaluator** | Primary, human | Eval engineer | Freeze the benchmark, run the baseline, score systems, publish results |
| **Annotator** | Primary, human | Data team member | Write and label human test messages under the guidelines |
| **Model Trainer** | Primary, human | Models engineer | Train LID and intent models, calibrate, set τ |
| **Operator** | Primary, human | Product engineer | Deploy, check health, configure |
| **External LLM** | Secondary, system | OpenAI-compatible gateway | Receive the compact masked payload (fallback) or baseline prompts |
| **Human Support Desk** | Secondary, system | Downstream queue in the client app | Receive `HUMAN_PRIORITY` messages |
| **Clock / Scheduler** | Secondary, system | Time source | Bucket insights by hour |

## 3. Actor generalisation

| General actor | Specialised actors | Notes |
|---|---|---|
| Human User | Demo User, Reviewer, Team Member | Uses the web UI. Needs no repository access |
| Team Member (is a Human User) | Pack Author, Evaluator, Annotator, Model Trainer, Operator | Has repository access. Can do anything a Human User can |
