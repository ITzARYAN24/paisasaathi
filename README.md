# PaisaSaathi: AI Agent for Digital Financial Literacy

PaisaSaathi ("money companion") is an AI agent that helps people in India use digital money safely. It is built in **IBM watsonx Orchestrate** and runs on **IBM Granite 4 H Small**.

> Student project for the Edunet Foundation and IBM SkillsBuild internship, Problem Statement No. 7. It is for education only and is not financial or legal advice. If you lost money to online fraud in India, call **1930** immediately.

**[Watch the demo video (2:18)](https://drive.google.com/file/d/1kebg5ZSFmDCyfQGfyBgQajpiylHX_kdz/view)**

![PaisaSaathi marks a QR code message as a scam](docs/images/scam-check.jpg)

## The problem

Many people now pay with UPI, but not everyone knows how to spot a scam, compare a loan or act after a fraud. The official rules exist, but they are long and hard to follow in an emergency.

**Who it is for:** first-time UPI users, senior citizens, students and small shopkeepers.

## What it does

- **Checks suspicious messages.** Gives a verdict, the reason, what to do now and one thing to remember.
- **Guides fraud victims.** Puts 1930, the bank and cybercrime.gov.in first, then explains the refund rules without promising money back.
- **Explains loans.** Turns a monthly rate into a yearly one and tells the user what to compare.
- **Makes a simple budget** from the user's income.
- **Explains UPI** in short steps.
- **Protects private numbers.** The web page hides OTPs, PINs, passwords and card numbers it recognises before a message is sent to IBM.
- **Stays in its limits.** Does not pick shares, answer off-topic questions, or ask for a PIN or OTP.

## How it works

```mermaid
flowchart LR
    U[User] --> C[Web page on localhost]
    C --> S[Local Python server]
    S --> A[PaisaSaathi agent in Orchestrate]
    A --> I[Instructions: rules, facts, examples]
    A --> G[IBM Granite 4 H Small on watsonx.ai]
    A -.-> K[(Knowledge base PDF)]
    G --> S
```

The local server keeps the IBM API key out of the browser. It hides private numbers, and it answers Hindi and Marathi messages itself with a notice to call 1930.

The solid lines are what answers questions today. The dotted line is attached but not in use yet. Granite 4 H Small did not pass IBM's tool-calling checks, so it cannot be relied on to search the knowledge base. The key facts are therefore written into the agent's instructions.

## Technology

| Part | Used for |
|---|---|
| IBM watsonx Orchestrate | Building and running the agent |
| IBM Granite 4 H Small | The language model |
| IBM watsonx.ai Runtime (Lite plan) | Hosting Granite |
| IBM Orchestrate ADK | Adding Granite to Orchestrate |
| Python (standard library only) | Local server for the web page |
| HTML, CSS and JavaScript | Chat page |

## Files

| Path | What it is |
|---|---|
| `agent/paisasaathi-agent.yaml` | The agent: instructions, model, welcome message and quick prompts |
| `web/` | Web page and local server |
| `knowledge/` | Knowledge base PDF and its setup file |
| `model/` | Granite model file and setup script |
| `PaisaSaathi-presentation.pptx` | Project presentation |
| `docs/problem-statement-7.pdf` | The official problem statement |
| `docs/test-results.md` | The 12 tests and their results |

## Set it up yourself

You need a watsonx Orchestrate account, a watsonx.ai project, an IBM Cloud API key and Python 3.11 or newer.

1. Run `model/add-granite.ps1` in PowerShell. It asks for your service URL, project ID and API key. The key stays hidden and is not saved in this repo.
2. The script installs the `orchestrate` command in `paisasaathi-granite\venv\Scripts` inside your user folder. Use it from this repo's folder to import the files:

```
orchestrate knowledge-bases import -f knowledge/knowledge-base.yaml
orchestrate agents import -f agent/paisasaathi-agent.yaml
```

3. Copy `web/config.example.json` to `web/config.json` and fill in your service URL and agent IDs.
4. On Windows, double-click `web/start.bat`. On other systems, run `python web/app.py`. Paste your API key when it asks. The page opens at `http://localhost:8000`.

The agent and knowledge YAML files were written from the live agent's settings and pass the ADK's format check. They have not been imported into a second account yet.

## Test results

All 12 tests passed through the web page on 27 December 2026, one run each. See [docs/test-results.md](docs/test-results.md).

## Known limits

- **English only.** The web page shows a notice for Hindi and Marathi. It does not catch Hindi typed in English letters.
- **Answers can change between runs.** On 1 January 2027, one refund question was wrong on the first try and right on the second. Check important answers with your bank.
- **It can add small details** that are not in its facts, so important answers should be checked.
- **The 2027 RBI fraud rules** were taken from news reports and still need checking against RBI's own document.

## Future scope

- Full Hindi and Marathi support
- Hosting the page online, so people can use it without installing anything
- Answers searched from the knowledge base (RAG)

## Sources

RBI, NPCI, Press Information Bureau, the Department of Telecommunications and news reports. The full list is in Section 12 of the knowledge base PDF.

Made by [ITzARYAN24](https://github.com/ITzARYAN24).
