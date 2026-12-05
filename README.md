# PartWise: AI advisor for cheaper and greener repairs

Team WinxClub · Tekion Tek-Qubit Hackathon · Theme 4: Sustainability

A customer books online and describes the problem in their own words. AI turns that description into suggested part lines, and the advisor confirms or edits them. When a part line is added to a repair order in Tekion ARC, PartWise searches new, remanufactured and recycled stock across **every rooftop in the dealer group**. It applies hard safety and warranty rules, scores the remaining options on price, wait, CO₂, warranty and car age, and explains the pick in plain language. The advisor approves in one click and the customer chooses on their phone. The choice is written back to ARC, a store-to-store transfer is requested, and the customer earns Green Points.

## Run it

Needs Python 3.10+ and Node 18+.

```powershell
pip install -r backend/requirements.txt
./run.ps1
```

Open http://localhost:8000. The first run builds the React app.

**Free AI key (optional, recommended):** copy `backend/.env.example` to `backend/.env`, paste a free key, and restart. Groq is the default (model `openai/gpt-oss-120b`; if Groq retires a model, PartWise switches to one the key can use): sign up at https://console.groq.com/keys (no card needed). Gemini, Cohere and OpenRouter keys also work; use only one. The key powers two things: turning the customer's own words into suggested parts, and writing the plain-language explanations. Without a key, a keyword matcher and a grounded template take over, so everything still works. The sidebar shows which mode is active.

**Real SMS (optional):** set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` and `TWILIO_FROM`. Without them, messages go to the in-app outbox and the phone preview.

**Dev mode (hot reload):** `python -m uvicorn --app-dir backend app.main:app --reload` and `npm run dev` in `frontend/` (opens on :5173 and proxies `/api`).

## Live deployment (Vercel)

Live at **https://partwise-ten.vercel.app** (customer booking at `/book`).

- `api/index.py` + `vercel.json`: one Python function serves the API and the prebuilt React app (`frontend/dist`, built locally before `vercel deploy --prod`).
- `GROQ_API_KEY` is an encrypted Vercel environment variable.
- **Durable data:** serverless disks are temporary, so `backend/app/blobstore.py` keeps a snapshot of the SQLite file in a *private* Vercel Blob store (`BLOB_READ_WRITE_TOKEN`). It restores on cold start, uploads after every write, and reloads when a request asks for a repair order another instance created. Locally (no token) it does nothing.

**Auto-deploy:** every push to `main` on GitHub builds and deploys to production automatically (Vercel builds the React app and the Python API itself). Pushes to other branches get their own preview URL. Manual fallback: `vercel deploy --prod`.

## Deploy elsewhere (Docker)

The repo includes a `Dockerfile` (builds the React app, serves everything from FastAPI) and a `render.yaml` blueprint.

1. On https://render.com, choose **New → Blueprint** and pick this GitHub repo.
2. When it asks for `GROQ_API_KEY`, paste your key. Keys live only in the host's settings, never in git.
3. Deploy. The app runs at `https://partwise-xxxx.onrender.com`, and customers book at `/book`.

Any Docker host works the same way (Railway, Fly.io, Google Cloud Run): `docker build -t partwise . && docker run -p 8000:8000 -e GROQ_API_KEY=... partwise`. On free plans the SQLite demo data resets when the instance restarts; use **Reset demo data** before presenting.

## Sign in

Staff pages need a login; the customer booking page and estimate links don't.

| Username | Role | Can do |
|---|---|---|
| `sneha` | Service advisor | Run PartWise, edit lines, approve estimates |
| `ravi` | Technician | Confirm each line on the car |
| `asha` | Parts clerk | Photo-grade and stock used parts, list supplier stock |
| `admin` | Dealer admin | Everything, including rules, learned weights, suppliers and reset |

All demo accounts use the password `partwise`. Set `DEMO_PASSWORD` (and optionally `AUTH_SECRET`) in the environment to change it and hide the demo list on the login page. While demo accounts are shown, the sidebar has a one-click role switcher. Every action is checked on the server and logged under the real staff name.

## Tests

`pip install -r backend/requirements-dev.txt && python -m pytest backend/tests` runs 18 tests (safety, warranty, recall, eligibility, money, AI guards, access control, the full customer journey). GitHub Actions runs them and the frontend build on every push.

## Answers to the judges' hardest questions (built into the prototype)

| Question | Where it's answered |
|---|---|
| "Tekion's dealers are mostly in North America." | **Reset demo data as → US**: a fictional Dallas–Fort Worth dealer group with $, sales tax, miles, US car models, English/Spanish customer pages and US disclosure framing. **India** switches back. Both are just `rules.yaml` regions. |
| "Franchise dealers don't stock salvage." | **Remanufactured first**: carmaker reman programmes get the biggest score bonus, other remanufacturers next, tested recycled last (`supply` in rules). Each option shows its supply tier. |
| "Carmakers won't like non-genuine parts." | Safety, warranty and recall work is always genuine-new (badge on every repair order). `oem_policy.genuine_only_makes` restricts a brand to carmaker-reman only. |
| "Has anyone validated this?" | **/survey**: a public 1-minute survey for advisors, parts managers and car owners. Real answers (never simulated) show on the Impact Dashboard and survive demo resets. |
| "Too many features for one demo." | **Presenter mode** (admin): a 4-page sidebar, larger text, and no technician step on stage. |
| "Where's the AI?" / "Isn't this a parts locator?" | **How it works**: what's AI vs rules, the supply tiers, and a comparison with recycled-part locators, parts marketplaces and carmaker reman catalogues. |
| "Your CO₂ numbers are too precise." | CO₂ shown as **ranges** (from `co2.*_range`); the ESG report lists each factor's source and labels assumptions as assumptions. |
| "Where do your numbers come from?" | **ROI calculator**: every input editable, every output shows its formula, assumptions labelled. |

## What's in the prototype

| Screen | What it does |
|---|---|
| **Customer booking** (`/book`, also linked in the sidebar) | The customer can **tap to speak in any language** (Hindi, Kannada, Tamil, English…). Groq Whisper transcribes the voice note and translates it to English for part matching; the audio isn't stored. Or they type: they enter their name, mobile, car (model, year, km, body), warranty (blank if unsure) and describes the problem in plain words. AI suggests likely parts; name and phone are never sent to the AI. They get a tracking link that says "your advisor is preparing your estimate" and turns into the estimate by itself once it's approved. |
| **Advisor Console** | Repair orders from ARC (mock) plus online bookings (refreshes every 5 s). Online bookings show the customer's words and the AI's suggested parts with confidence. The advisor edits lines: remove, add from the catalog, or add a part that isn't listed (name, category, price; safety rules apply by category). *Run PartWise* shows the pipeline (stock search → rules → scoring → AI). Each line shows the decision, the AI reason, the impact (₹, CO₂, wait, points) and every option in the network with a score breakdown or the reason it was excluded. The advisor can override; an override needs a reason, which is audited. *Approve & send* texts the customer and shows their phone live. |
| **Customer app** (`/c/<token>`) | Mobile page from the SMS link: compare options, see why, choose, and earn Green Points toward a reward. |
| **Impact Dashboard** | The four pilot metrics (recycled uptake, ₹ saved per RO, wait days avoided, kg CO₂ avoided), trends, per-rooftop and per-category views, and the "three winners" business case (customer, dealer group, Tekion). Exports a CO₂ report as CSV. |
| **Photo Grading** (`/grade`) | A parts clerk photographs a used part (up to 3 photos, shrunk in the browser). A vision model (auto-detected; Groq `qwen/qwen3.8-27b`) grades it A/B/C/Reject against a fixed rubric and lists defects and good signs. Rules then block non-parts, wrong parts and safety-critical categories, flag low confidence, and suggest price and warranty from the grade. The clerk confirms before stocking, and both grades are audited. The photo travels with the part, so advisors and customers see the actual item. |
| **Marketplace** (`/marketplace`) | Independent remanufacturers, dismantlers and carmakers' exchange programmes (fictional partners) list stock once. PartWise offers it on every matching repair order next to the group's own stores, under the same rules (grade, warranty, cheaper and greener than new), plus a minimum supplier rating. Customer picks become supplier orders. Suppliers pay Tekion a monthly listing fee, shown on the dashboard. |
| **ESG Report** (`/report`) | A printable CO₂ and circularity report ("Save as PDF") for the dealer group or a carmaker partner (filter by make): CO₂e avoided, parts reused, reuse rate, idle stock recovered, safety lines kept new, by store, category, make and sourcing, with the methodology. Framed to support SEBI BRSR Principle 6 disclosures, with a review caveat. CSV export. |
| **Dealer margin** | Every option shows the dealer's margin; each estimate shows the margin for the chosen mix vs all-new, plus idle stock turned into cash. The dashboard has a "Dealer view: does it pay?" panel. Margin assumptions are in `rules.yaml` → `dealer`. |
| **Recall check** | Open manufacturer recalls are matched by vehicle and part (RECALL-01): the part is replaced free and used options are blocked. |
| **Labour + GST** | Estimates show parts, labour (hours × rate) and GST, for the advisor and the customer (`rules.yaml` → `billing`). |
| **Used-part acknowledgement** | Before confirming, the customer ticks "I understand this is a tested remanufactured part (grade A) with a 12-month written warranty" for each used part; it's stored and audited. |
| **Technician check** | Before an estimate can be sent, a technician confirms each line on the car (fault confirmed, fitment matches, used part bench-tested), or marks it not needed. The customer sees "Inspected by technician". It can be switched off in rules (`workflow.require_technician_check`). |
| **Idle-stock alerts** | The Advisor Console lists parts unsold for 12+ months that fit a repair order waiting today, within the dealer's rules, so dead stock becomes a sale. |
| **WhatsApp** | After approval, one tap opens WhatsApp with the customer's number and the estimate link already written. It's free and needs no API account. |
| **Customer page in Hindi / ಕನ್ನಡ** | A language switch on the estimate page. Labels are translated by hand; AI translates the explanations, and any translation that changes a number or price is dropped. Voice bookings in Hindi or Kannada open in that language automatically. |
| **Parts Network** | Rooftop map with the transfer radius, idle (12+ month) stock value per store, transfers PartWise requested, and a searchable inventory. |
| **Learned weights** (top of Rules & What-if) | Every time a customer is offered a recycled part next to a new one, PartWise records how much better the green option was on price, wait, CO₂, warranty and car-age fit, and whether they took it. A NumPy logistic regression (Newton's method) shows which factors really drive acceptance, its prediction accuracy against a baseline, and suggested weights blended with the policy in proportion to the evidence. Learning never lowers the CO₂ weight. **Try in What-if** previews the effect; **Publish** creates an audited rules version. The 90-day history is a simulated pilot (labelled as such); live customer choices are added as they happen. |
| **Rules & What-if** | Versioned `rules.yaml` validated by Pydantic. Weight sliders re-score a real RO live and highlight picks that change before you publish. |
| **Audit Log** | Every rule hit, score, AI call (PII: none), approval, override, SMS, customer choice, transfer and ARC write-back. |
| **New repair order** | Create any RO (existing or new customer/vehicle, any parts) and run PartWise on it. |

## From the customer's words to part lines (`backend/app/diagnose.py`)

The LLM gets the complaint text, the car (model, year, km) and the parts catalog, and returns suggested part IDs with confidence and reason. Any ID that isn't in the catalog is dropped. Without a key, a regex keyword matcher maps phrases like "won't start, clicking" → starter motor, or "AC blowing warm air" → AC compressor. Suggestions are never quoted directly: the advisor confirms them first.

## How it decides (`backend/app/engine.py`)

1. **Rules engine.** A safety-critical category means a new part only (SAFETY-01). An active factory warranty (WAR-01) or a covering extended warranty (WAR-02) means the warranty-approved part at ₹0.
2. **Eligibility.** A recycled or reman part must meet the minimum grade, the transfer radius and the minimum warranty, must not go on a car under the young-car age, and must be cheaper *and* greener than the best new option.
3. **Scoring (NumPy).** Each feature is min-max normalised across candidates and weighted (price 35, wait 20, CO₂ 25, warranty 10, car-age fit 10 by default). The highest score wins.
4. **AI explainer.** A free-tier LLM (Groq `openai/gpt-oss-120b` by default, JSON output, see `backend/app/llm.py`) gets only the decision data, never the customer's name, phone or VIN. A grounding guard rejects any ₹ figure that isn't in the facts and falls back to the template. The LLM explains; it never decides. Click *What the AI saw* on any line to see the exact payload.

CO₂ model: reman = 18% of new (BORG LCA), tested recycled = 8% of new, plus 0.15 kg/km for the transfer and 2 kg of inbound freight for a factory order. All of these are configurable in YAML.

## Prototype vs production

| Deck stack | Prototype |
|---|---|
| React, TypeScript, Tailwind | Same |
| FastAPI, Pydantic, YAML rules, NumPy | Same |
| LLM API, JSON output | Any free OpenAI-compatible API (Groq / Gemini / Cohere / OpenRouter) over plain HTTPS, no SDK; keyword matcher and grounded template as fallback |
| PostgreSQL, Redis cache | SQLite, with an LLM-response cache table (single-file demo) |
| Tekion APIs | Mock ARC data; write-backs are logged as `PATCH /arc/v1/...` audit events |
| Twilio | Real when env vars are set, otherwise an in-app outbox |

All dealer, customer and stock data is illustrative sample data. **Reset demo data** (sidebar) restores the starting state.
