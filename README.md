# Maktaba AI Commons — Prototype 01: Knowledge Withdrawal Test

## Project Vision

Maktaba AI Commons is an open-source initiative to help African public libraries build, operate and govern their own AI-powered knowledge services. It aims to make locally relevant information more accessible, including in English and Kiswahili, while reducing dependence on external commercial AI providers.

Its central innovation is the **Library Independence Kit**: a proposed collection of tools and practices that will enable libraries to manage their knowledge sources, control what AI systems can retrieve, operate locally and offline, and maintain or replace their technology without vendor lock-in.

**Current progress:** Prototype 01 demonstrates one foundational capability: a library operator can approve or withdraw knowledge sources, and those decisions remain enforced by the local retrieval system after restart. Generative AI integration, multilingual evaluation and broader community-governance capabilities are planned development stages.

**Status:** standalone local demo, **not** an AI chatbot, not a production multi-user library service.

## What it proves

1. Documents are added as **draft**; an explicit approval makes them searchable.
2. Search returns **only approved** documents, with title, creator, licence and a source excerpt.
3. Withdrawal updates the authoritative status **and** deletes the document from the SQLite full-text index.
4. A search query **also joins the authoritative approval status**, defending against a stale search index.
5. Withdrawal survives application restart and is covered by automated tests.

The search performs full-text matching only (SQLite FTS5); no generative AI or cloud API is used. This does **not** prove deletion from caches, backups, other storage systems or any language-model weights. It is a limited retrieval-layer permission test.

## Requirements

- Windows 10/11, Python **3.10 or newer** with `python` on the PATH (Python 3.11+ recommended).
- A recent Python build with SQLite FTS5 (standard Python installers generally include it).
- No additional software, GPU or internet connection after installation.

## Windows PowerShell: first run

Unzip the package, open PowerShell in the extracted `maktaba-prototype01` folder, then run:

```powershell
python --version
python -m unittest discover -s tests -v
python seed.py --approve
python app.py
```

If `python` is not found, try `py` in place of `python`. **Do not** run `seed.py --approve` with real library content until permission has been verified. Seeded documents are original text released by the project under CC0-1.0 for this demonstration.

Open **http://127.0.0.1:8765** in the browser. In **Search approved knowledge**, search `solar` and check the result. Find the matching document in the registry, select **Withdraw**, then search `solar` again. It should return zero results. Press `Ctrl+C` to stop the server, restart with `python app.py` and repeat the search. Withdrawn content should still be excluded.

Try `wanafunzi` for Kiswahili retrieval. This is word matching, **not translation**. Try adding a new draft: it should not appear in search until approved.

## Re-running tests

```powershell
python -m unittest discover -s tests -v
```

All tests run against fresh temporary databases and do not modify your `maktaba.db`.

## Fresh demo reset (destroys only your local demo database)

Stop the server first. If you have entered any content you want to keep, **make a backup** before deleting the database.

```powershell
Remove-Item .\maktaba.db
python seed.py --approve
python app.py
```

## Structure

- `app.py` — local HTTP server, endpoints and admin token; binds to `127.0.0.1` only.
- `index.html` — keyboard-friendly browser interface.
- `database.py` — SQLite document registry, FTS5 index, approval/withdrawal, query enforcement.
- `seed.py` — three original CC0-1.0 demo documents; `--approve` explicitly approves them.
- `documents/` — original demonstration texts (no third-party copyrights).
- `tests/test_withdrawal.py` — programmatic verification of critical cases.
- `requirements.txt` — no external dependencies.

## Security boundaries

- This is single-operator local-only software. It provides a random session token for browser POSTs but **no login, user accounts, TLS, authentication policies, or role-based access control**.
- Do **not** expose port 8765 on the internet, publish `maktaba.db`, or ingest private, confidential or sensitive information.
- The prototype retains withdrawn source text in the local documents table for auditing and reversible reapproval. It hides that text from its search API, but it is **not a secure erase system**.
- Auditing records only status changes, not access logs or identity verification.
- Source licence information is entered by the operator; no automated copyright verification.
- Do not imply that retrieval checks alone guarantee a future model cannot reveal withdrawn information. Model integration needs independent testing.

## Mozilla Fellowship proof

A reviewer can run the tests, search an approved source, withdraw it, verify that search no longer retrieves it, then restart and verify persistence. Demonstrating these **specific and limited** properties is more credible than presenting it as a finished community-owned AI system.

© Maktaba AI Commons prototype authors. All **three original sample texts** and this README are dedicated under CC0-1.0. The software source is provided under the MIT License in `LICENSE`.
