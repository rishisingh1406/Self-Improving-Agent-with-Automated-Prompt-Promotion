# Self-Improving Agent with Automatic Prompt Promotion

A production-oriented self-improvement system that evaluates an active production prompt, identifies concrete failures, generates targeted prompt candidates, evaluates candidates against the same regression suite, applies an explicit promotion policy, requires human approval before production changes, maintains complete prompt version history, and supports safe rollback.

The system is designed around a simple principle:

> **An LLM can propose improvements, but evaluation and human approval decide what reaches production.**

---

## Overview

Large Language Model applications often depend heavily on system prompts. Improving those prompts manually can become slow, subjective, and difficult to reproduce.

This project turns prompt improvement into a controlled engineering workflow.

Instead of manually editing a production prompt:

```text
Edit Prompt
    ↓
Hope It Improved
    ↓
Deploy
```

the system follows:

```text
Production Prompt
       │
       ▼
Evaluate Against Regression Suite
       │
       ▼
Identify Failures
       │
       ▼
Generate Targeted Candidate
       │
       ▼
Persist New Prompt Version
       │
       ▼
Evaluate Candidate
       │
       ▼
Baseline vs Candidate Tournament
       │
       ▼
Promotion Policy
       │
       ├───────────────┐
       │               │
     Reject          Promote
       │               │
       ▼               ▼
     Stop        Request Approval
                       │
                       ▼
                Human Approval
                       │
                 ┌─────┴─────┐
                 │           │
               Reject      Approve
                 │           │
                 ▼           ▼
                Stop      Production
                               │
                               ▼
                           Rollback
```

The result is a versioned, evaluated, auditable, and reversible prompt-improvement pipeline.

---

# Key Features

- Versioned production prompts
- PostgreSQL-backed prompt registry
- Regression-based prompt evaluation
- Automatic failure extraction
- Targeted candidate generation
- Candidate persistence
- Fair baseline-vs-candidate tournaments
- Explicit promotion policy
- Human-in-the-loop approval
- Prompt activation/deactivation
- Complete promotion history
- Audit changelog
- Rollback to previous prompt versions
- End-to-end integration tests
- Deterministic test fixtures for reproducible improvement cycles

---

# Architecture

The core system consists of several independent components.

```text
                         ┌──────────────────────┐
                         │   Production Prompt   │
                         │         V1           │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │  Evaluation Runner   │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │  Failed Test Cases   │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │ Candidate Generator  │
                         │      LLM-powered     │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │ Candidate Prompt V2  │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │ Tournament Runner    │
                         │                      │
                         │ V1 vs V2             │
                         │ Same 30 cases        │
                         └──────────┬───────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │ Promotion Policy     │
                         └──────────┬───────────┘
                                    │
                         ┌──────────┴───────────┐
                         │                      │
                       Reject                 Promote
                         │                      │
                         ▼                      ▼
                       Stop             Approval Requested
                                               │
                                               ▼
                                        Human Reviewer
                                               │
                                      ┌────────┴────────┐
                                      │                 │
                                   Reject            Approve
                                      │                 │
                                      ▼                 ▼
                                     Stop          Production V2
```

---

# Core Components

## 1. Prompt Registry

The prompt registry treats prompts as production artifacts rather than static strings.

Each prompt version contains information such as:

- Agent
- Prompt text
- Version number
- Parent version
- Evaluation scores
- Approval status
- Active status
- Promotion information
- Change reason
- Timestamps

Conceptually:

```text
Agent
  │
  ├── Prompt V1
  │      └── parent: none
  │
  ├── Prompt V2
  │      └── parent: V1
  │
  ├── Prompt V3
  │      └── parent: V2
  │
  └── Prompt V4
         └── parent: V3
```

Previous versions are never overwritten.

This makes prompt evolution traceable.

---

# 2. Evaluation Runner

The evaluation runner executes a prompt against a regression suite.

Each evaluation case contains:

```text
case_id
question
expected_answer
```

The runner generates an answer and compares it against the expected result.

The evaluation produces metrics including:

- Overall score
- Faithfulness score
- Relevancy score
- Correctness score
- Individual case results
- Failed cases

For example:

```text
30 regression cases

Passed: 29
Failed: 1

Overall Score:
29 / 30
= 0.9667
= 96.67%
```

The important property is that candidates and production prompts are evaluated using the same evaluation process.

---

# 3. Failure Extraction

When the production prompt fails evaluation cases, the system converts those failures into structured information.

A failure contains information such as:

```text
Case ID
Input
Expected Answer
Actual Answer
Failure Reason
Metric
```

This allows candidate generation to focus on actual problems rather than making random prompt modifications.

Example:

```text
case_02

Input:
Question 2

Expected:
The expected answer is correct.

Actual:
Wrong answer.

Failure:
Evaluation case failed.

Metric:
correctness
```

---

# 4. Candidate Generator

The candidate generator uses an LLM to propose a new prompt based on the concrete evaluation failures.

The LLM receives:

```text
Current Production Prompt
+
Evaluation Failures
```

and is instructed to produce:

```json
{
  "prompt_text": "...",
  "rationale": "...",
  "targeted_failures": ["case_02"],
  "expected_improvements": [
    "Improve correctness",
    "Address failing regression case"
  ]
}
```

The candidate generator is intentionally constrained.

The LLM is not allowed to decide whether its own candidate should enter production.

It only proposes a candidate.

---

# 5. Candidate Persistence

Every generated candidate is persisted as a new prompt version.

For example:

```text
V1
│
└── V2
```

V2 stores:

```text
prompt_text
parent_version = 1
change_reason
evaluation scores
approval status
active status
```

Initially:

```text
V2
approval_status = pending
active = false
```

This ensures that generating a candidate does not automatically change production behavior.

---

# 6. Tournament Runner

The tournament runner performs a fair comparison between the current production prompt and the candidate.

Both prompts receive:

- The same regression cases
- The same evaluation runner
- The same scoring mechanism

Conceptually:

```text
             30 Cases
                │
        ┌───────┴───────┐
        │               │
        ▼               ▼
       V1              V2
    Baseline         Candidate
        │               │
        ▼               ▼
     29/30            30/30
     96.67%           100%
```

This makes the comparison reproducible and prevents candidates from being evaluated using a different benchmark.

---

# 7. Promotion Policy

A candidate is not promoted simply because it has a higher score.

The promotion policy defines the minimum improvement required.

Example:

```python
PromotionPolicy(
    min_improvement_margin=0.03
)
```

If:

```text
Baseline = 0.9667
Candidate = 1.0000
```

then:

```text
Improvement
= 1.0000 - 0.9667
= 0.0333
```

Since:

```text
0.0333 > 0.03
```

the candidate satisfies the promotion policy.

The promotion decision contains:

```text
promote
baseline_score
candidate_score
improvement_margin
regressions
reason
```

This separates evaluation from deployment decisions.

---

# 8. Human-in-the-Loop Approval

One of the most important design decisions in this project is that the improvement loop does **not** automatically deploy an LLM-generated prompt.

When a candidate passes the promotion policy:

```text
Candidate
   ↓
Promotion Policy
   ↓
PASS
   ↓
Approval Requested
   ↓
Pending
```

The candidate remains:

```text
approval_status = pending
active = false
```

A human reviewer must explicitly approve it.

Only after approval:

```text
pending
   ↓
approved
   ↓
active
```

This creates a safety boundary between:

```text
AI-generated change
```

and:

```text
Production change
```

---

# 9. Prompt Promotion

After human approval, the candidate becomes the active production prompt.

For example:

```text
Before:

V1 → ACTIVE


After approval:

V1 → inactive
V2 → ACTIVE
```

The previous prompt is preserved.

This means the system has a complete history of how production behavior evolved.

---

# 10. Rollback

Because every prompt version is preserved, the system can restore an earlier version.

Example:

```text
Production History

V1
 ↓
V2
 ↓
V3
 ↓
V4
```

If V4 later proves problematic:

```text
V4
 ↓
ROLLBACK
 ↓
V1
```

After rollback:

```text
V1 → ACTIVE

V2 → inactive
V3 → inactive
V4 → inactive
```

No prompt versions are deleted.

Rollback is therefore a state transition rather than destructive data modification.

---

# Self-Improvement Loop

The complete improvement cycle is implemented by `ImprovementLoop`.

The workflow is:

```text
1. Get active production prompt
             ↓
2. Evaluate baseline
             ↓
3. Extract failures
             ↓
4. Generate targeted candidate
             ↓
5. Persist candidate
             ↓
6. Run baseline/candidate tournament
             ↓
7. Persist candidate scores
             ↓
8. Evaluate promotion policy
             ↓
9. Reject OR request approval
             ↓
10. Human approval
             ↓
11. Promote to production
```

The loop intentionally stops after requesting approval.

It does not silently continue changing production prompts.

---

# Day 90 End-to-End Evidence

The system was tested through three complete improvement cycles.

The test uses:

```text
30 regression cases
```

The initial production prompt intentionally fails one regression case.

---

## Initial Baseline

Production prompt:

```text
V1
```

Evaluation:

```text
Passed: 29 / 30
Failed: 1 / 30

Score:
0.9667

Percentage:
96.67%
```

The failing case is:

```text
case_02
```

---

# Cycle 1

```text
V1
 ↓
Evaluate
 ↓
29/30
 ↓
Failure detected
 ↓
Generate V2
 ↓
Evaluate V2
 ↓
30/30
 ↓
Promotion policy
 ↓
Approval requested
 ↓
Human approval
 ↓
V2 becomes production
```

Result:

```text
V1: 96.67%
V2: 100.00%
```

Improvement:

```text
1.0000 - 0.9667
= 0.0333
```

V2 was approved and promoted.

---

# Cycle 2

V2 became the new production baseline.

```text
V2
 ↓
Evaluate
 ↓
Generate V3
 ↓
Tournament
 ↓
Promotion policy
 ↓
Human approval
 ↓
V3 becomes production
```

Result:

```text
V2 → V3
```

The candidate again passed the promotion workflow.

V3 was approved and promoted.

---

# Cycle 3

V3 became the new production baseline.

```text
V3
 ↓
Evaluate
 ↓
Generate V4
 ↓
Tournament
 ↓
Promotion policy
 ↓
Human approval
 ↓
V4 becomes production
```

Result:

```text
V3 → V4
```

V4 was approved and promoted.

---

# Score Trend

The integration test verifies that candidate scores are non-decreasing across the three improvement cycles.

Conceptually:

```text
96.67%
   │
   │       ┌──────────
   │       │
   │       │
   │───────┘
   │
   └────────────────────
       V1    V2    V3    V4
```

The important property is not simply that a candidate was generated.

The candidate had to:

1. Address an actual failure.
2. Be evaluated against the regression suite.
3. Beat the baseline according to the promotion policy.
4. Receive human approval.
5. Become the new production version.

---

# Rollback Evidence

After V4 became active, the integration test intentionally rolls the system back to V1.

```text
Production before rollback:

V4 → ACTIVE
```

Rollback:

```text
rollback(agent_id, version=1)
```

Final state:

```text
V1 → ACTIVE

V2 → inactive
V3 → inactive
V4 → inactive
```

The original production prompt is restored:

```text
ORIGINAL PROMPT
```

The intermediate versions remain preserved.

---

# Audit Trail

The prompt registry maintains a changelog for important state transitions.

The Day 90 integration test verifies:

```text
approval_requested = 3
approval_granted   = 3
promotion          = 4
rollback           = 1
```

This provides an audit trail for the lifecycle of prompt versions.

A production system should be able to answer:

```text
Which prompt is active?
Who approved it?
Why was it promoted?
Which version did it replace?
What was its evaluation score?
Can we restore an earlier version?
```

The registry architecture is designed to answer those questions.

---

# Project Structure

The project is organized around clear responsibilities.

```text
app/
│
├── db/
│   ├── database.py
│   ├── models.py
│   └── repositories.py
│
├── evaluation/
│   ├── models.py
│   ├── runner.py
│   └── scoring.py
│
├── improvement/
│   ├── candidate_generator.py
│   ├── loop.py
│   └── tournament.py
│
├── promotion/
│   ├── decision.py
│   └── models.py
│
├── schemas/
│   └── candidate.py
│
└── llm/
    └── client.py
```

Tests:

```text
tests/
│
├── integration/
│   ├── test_day90_improvement_cycles.py
│   ├── test_improvement_loop.py
│   └── test_tournament_persistence.py
│
└── ...
```

---

# Important Design Decisions

## Same Evaluation Suite

The baseline and candidate are always evaluated against the same regression cases.

This makes score comparisons meaningful.

---

## Versioned Prompts

Prompts are treated as immutable historical artifacts.

Instead of:

```text
UPDATE production_prompt
```

the system creates:

```text
V1
V2
V3
V4
```

This provides traceability and rollback.

---

## Explicit Promotion Policy

Evaluation and promotion are separate concerns.

A candidate can be evaluated successfully without automatically becoming production.

The promotion policy provides a deterministic decision boundary.

---

## Human Approval

The LLM does not control production deployment.

The LLM generates a candidate.

The evaluator measures it.

The promotion policy decides whether it qualifies.

A human decides whether it can become production.

---

## Auditability

Prompt changes create persistent records.

This makes it possible to inspect the evolution of a production prompt over time.

---

## Reversible Changes

Every production prompt has a version history.

If a later version causes problems, an earlier version can be restored.

---

# Testing

The integration suite validates the complete improvement workflow.

Run:

```bash
pytest tests/integration -v
```

Expected result:

```text
========================= test session starts =========================

collected 3 items

tests/integration/test_day90_improvement_cycles.py
PASSED

tests/integration/test_improvement_loop.py
PASSED

tests/integration/test_tournament_persistence.py
PASSED

===================== 3 passed =====================
```

The tests validate:

- Improvement cycle execution
- Candidate generation
- Candidate evaluation
- Tournament comparison
- Promotion decisions
- Human approval state
- Prompt persistence
- Multiple prompt versions
- Score trend
- Rollback
- Changelog entries
- Final production state

---

# Deterministic Integration Testing

The end-to-end Day 90 test uses a deterministic fake LLM.

Instead of depending on a real external LLM during the integration test, the test generates predictable candidates:

```text
V2
V3
V4
```

The answer generator is also deterministic.

The baseline intentionally fails:

```text
Question 2
```

while improved prompts return the expected answer.

This makes the test:

- Reproducible
- Fast
- Independent of external LLM availability
- Suitable for CI
- Easy to reason about

The real LLM integration can therefore be tested separately from the core improvement workflow.

---

# Production Safety Model

The project follows a layered safety model.

```text
                 LLM
                  │
                  ▼
          Candidate Generation
                  │
                  ▼
             Evaluation
                  │
                  ▼
         Baseline Comparison
                  │
                  ▼
         Promotion Policy
                  │
                  ▼
          Human Approval
                  │
                  ▼
             Production
                  │
                  ▼
              Rollback
```

No single component has unrestricted control over production.

---

# What This Project Demonstrates

This project demonstrates several important production AI engineering concepts:

### Evaluation-Driven Development

Prompt changes are evaluated using measurable regression tests instead of subjective judgment.

### Prompt Versioning

Prompts are managed as versioned production artifacts.

### Automated Candidate Generation

An LLM can analyze failures and propose targeted improvements.

### Regression Protection

Candidates are tested against an existing regression suite before deployment.

### Promotion Gates

A candidate must satisfy explicit quantitative requirements.

### Human-in-the-Loop Systems

Production changes require explicit human approval.

### Auditability

Every important prompt lifecycle event is persisted.

### Safe Rollback

Production behavior can be restored to an earlier known version.

### Self-Improvement

The system can repeatedly evaluate its own production prompt and generate candidates based on observed failures.

---

# Limitations

This project is a production-oriented prototype rather than a fully autonomous enterprise deployment system.

Current limitations include:

- Evaluation quality depends on the regression dataset.
- The current example uses deterministic evaluation behavior.
- Candidate quality depends on the underlying LLM.
- Promotion policy currently focuses primarily on score improvement.
- Human approval is modeled through the repository workflow rather than a complete production UI.
- More sophisticated regression detection can be added.
- Additional metrics can be incorporated into promotion decisions.
- Observability and distributed tracing can be added around the improvement workflow itself.
- Automated monitoring after deployment can be added in a future version.

These limitations are intentional boundaries for v1.

---

# Future Improvements

Possible future versions could add:

## Online Evaluation

Evaluate prompts using real production traffic samples.

## Canary Deployment

Deploy a candidate to a small percentage of traffic before full promotion.

## Automatic Post-Deployment Monitoring

Monitor the new prompt after deployment and automatically detect regressions.

## Multi-Metric Promotion

Instead of evaluating only the overall score:

```text
Correctness
Faithfulness
Relevancy
Latency
Cost
Safety
```

could all become promotion constraints.

## Human Approval UI

Build a dashboard where reviewers can inspect:

```text
Baseline Prompt
Candidate Prompt
Score Difference
Failed Cases
Candidate Rationale
Expected Improvements
```

before approving.

## Automatic Rollback

If a newly promoted prompt causes a measurable production regression, automatically restore the previous stable version.

## Candidate Tournaments

Generate multiple candidates and select the strongest candidate rather than evaluating only one candidate.

---

# V1 Definition

Version 1 of this project provides the complete controlled self-improvement workflow:

```text
Evaluate
   ↓
Detect Failure
   ↓
Generate Candidate
   ↓
Persist Version
   ↓
Evaluate Candidate
   ↓
Compare Against Baseline
   ↓
Apply Promotion Policy
   ↓
Request Human Approval
   ↓
Approve
   ↓
Promote
   ↓
Version
   ↓
Rollback if Necessary
```

The system has been validated through end-to-end integration tests covering three sequential improvement cycles and a rollback.

---

# Final Result

The final architecture treats prompt improvement as a software lifecycle rather than an ad-hoc LLM operation.

The system can answer:

> **Can this prompt be improved?**

through evaluation.

It can answer:

> **Did the proposed version actually improve?**

through tournament comparison.

It can answer:

> **Is the improvement large enough to consider for production?**

through the promotion policy.

It can answer:

> **Should this AI-generated change actually reach production?**

through human approval.

And it can answer:

> **What happens if the new version is bad?**

through versioning and rollback.

---

# Day 91 — V1 Shipped

This project started as a prompt improvement problem and evolved into a controlled self-improvement platform with:

- Evaluation
- Regression testing
- Candidate generation
- Versioning
- Tournament comparison
- Promotion gates
- Human approval
- Audit logging
- Rollback

The core principle is:

> **AI proposes. Evaluation measures. Policy gates. Humans approve. Versioning preserves. Rollback protects.**

**Status: v1 complete.**
