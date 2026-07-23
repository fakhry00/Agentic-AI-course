# COSC726 — Agentic Artificial Intelligence

**Your coursework repository.** One repo, built up week by week into your project.

Module leader: Dr Fakhreldin Saeed · 14 weeks · 2 h lecture + 2 h supervised lab

---

## First 10 minutes (Week 1, Lab 0)

```bash
git clone <your-classroom-repo-url> cosc726-<surname>
cd cosc726-<surname>

python -m venv .venv                 # skip if you work in Google Colab
source .venv/bin/activate            # Windows: .venv\Scripts\activate

python -m pip install -r requirements.txt   # pinned — do NOT upgrade mid-term
python smoke_test.py                        # expect: ALL CHECKS PASSED
```

Then run this week's trace simulator:

```bash
python week01/COSC726_W01_hello_agent_mock.py --self-test    # TRACE SELF-TEST PASSED
python week01/COSC726_W01_hello_agent_mock.py --mock --fast
```

Push once. **CI should go green.** That green tick is your Week 1 evidence.

---

## What is already set up for you

You **inherit** these practices — you do not have to build them:

| Tool | Purpose | Run it yourself |
|---|---|---|
| `pytest` | Automated tests | `pytest -q` |
| `ruff` | Linting + import order + formatting | `ruff check .` |
| GitHub Actions | CI on every push and pull request | see `.github/workflows/ci.yml` |
| `smoke_test.py` | One-command environment check | `python smoke_test.py` |

CI runs exactly what you can run locally. If it passes here and fails there, the
difference is your environment — and diagnosing that is the point of Week 1.

---

## Folder map

```
week01/ … week12/    one folder per week — push your executed lab here
project/             your running system; the ModelClient seam lands here in Week 4
evals/               the evaluation spine: starts Week 3, grows weekly, frozen Week 11
tests/               automated tests (yours and ours)
.github/workflows/   CI pipeline
MEMO_TEMPLATE.md     the six-question decision memo every lab closes with
.env.example         copy to .env for secrets — .env is git-ignored, never commit it
```

---

## The weekly loop

1. **Open** that week's lab notebook in Google Colab.
2. **Do the lab.**
3. **Push the final version**: `File → Save a copy in GitHub` → this repo,
   path `weekNN/lab.ipynb`, with a commit message that says what changed.
4. **Tag the checkpoint** once it works: *Releases → new tag* → `week-NN-complete`.
5. **Check CI is green.**

**Deadline:** pushed before the next lecture. The teaching team reads this
repository directly — there is no separate upload.

> Colab resets between sessions. **GitHub is your permanent record.** Push before
> you close the tab.

---

## The standing requirement

Every lab closes with a half-page decision memo — copy `MEMO_TEMPLATE.md` into
`weekNN/memo.md` and answer six questions:

1. Better than what? 2. Measured by what? 3. At what cost?
4. Under what failure conditions? 5. How reproducible? 6. What decision follows?

It is formative (no direct marks), but it is the postgraduate standard, and it
feeds your project report and the exam's design question.

Two rules that apply from Week 4 onward: **baselines come before added
architecture**, and **failures are proven by test, not narrated.**

---

## Five rules that keep you safe

- **Never commit API keys or secrets.** Use `.env` (git-ignored); commit only `.env.example`.
- **Colab is temporary.** Push to GitHub or it did not happen.
- **Commit messages are evidence.** "fix bug" tells a marker nothing.
- **Your own work.** Declare AI assistance; this repo's history is your process evidence.
- **Stuck?** Push what you have and open an Issue tagged for a demonstrator. A broken push beats no push.

---

## Assessment

Exam 70% · Project 20% · Reflection 10%. Labs are **formative gates** that feed
the project and the exam's design question — they carry no direct marks, but the
project expects the evidence they produce.
