# PartWise demo script (about 5 minutes)

> **Tight 3-minute version:** sign in as admin → **Presenter mode: on** → **Reset demo data** → switch to Sneha → open RO-24817 → Run PartWise → Approve → customer picks on the phone → Dashboard → **How it works**. Everything else is for questions.

Before you start, sign in as **Dealer Admin** (any demo account; password `partwise`) and click **Reset demo data**. Then use the sidebar role switcher: **Sneha (advisor)** runs PartWise and approves, **Ravi (technician)** inspects and confirms. Showing the switch is itself a point: each role sees only its own pages and can only do its own job. Use a wide browser window so the live phone preview sits next to the repair order.

**Presenter mode** (admin, in the sidebar) turns off the technician confirmation and the inspection step so the story stays short, and makes the text larger. Turn it **off** if you want to show the full technician flow.

## 1. The idea (20s)
"PartWise sits on top of the repair order in Tekion ARC. ARC already knows the parts and the stock at every store. PartWise does one thing: when a part isn't safety-critical, it compares the new part with a recycled or remanufactured one and recommends the recycled one if it's safe, cheaper and greener, with a plain reason and the warranty."

## 2. The hero repair order (90s): RO-24817, 2017 Hyundai i20
Sign in as Sneha, open **Repair orders**, then **RO-24817**.
- Click **Run PartWise**. Point at the three steps: rules, scoring, explanation.
- **Brake pads → NEW ONLY.** "Safety rule. Only a new part is allowed." Click **Why not recycled?** to show that a recycled set was found and blocked.
- **Alternator → RECYCLED · RECOMMENDED.** "Saves ₹3,500, ready today instead of tomorrow, 12-month warranty, about 70 kg CO₂ avoided, and +140 Green Points." (CO₂ figure: VRA 2024 per-part data; open **How it works** to show the source for every part.) Click **Compare options** to show every option, the score bars, and why the others were excluded.
- **AC compressor → COVERED · ₹0.** "Covered by the extended warranty, so the customer pays nothing."
- Each card has one plain sentence of reason. The AI only writes that sentence; the rules and scoring decide.

## 2b. Technician check (15s, skip in presenter mode)
- "Before the estimate goes to the customer, the technician confirms each line on the car." Switch to **Ravi**, click **Confirm all**. The lines show "Confirmed by Ravi".

## 3. One-click approve and the customer's phone (60s)
- Switch back to **Sneha** and click **Approve & send to customer**. The SMS and the live phone preview appear on the right. **Send on WhatsApp** opens WhatsApp with the link written.
- On the phone, switch to **हिंदी** or **ಕನ್ನಡ**: labels, reasons and part names change, and every price stays identical.
- The customer sees 2 options for the alternator, *Recommended · saves ₹3,500*, and the plain reason. They tick "I understand this is a used part" and tap **Confirm my choices**.
- **+140 Green Points, 400 / 500.** The card shows the reward at 500 points: a free premium car wash plus a ₹500 service voucher, and how many points are left.
- Back on the repair order: *Customer approved*, a transfer from Indiranagar to Koramangala requested in ARC, and the choice written back.

## 4. Real customer input, and why a technician comes first (60s)
- Hand a judge a phone (or open **Customer booking page ↗** from the sidebar) at `http://<laptop-ip>:8000/book`. They type their own car and problem, e.g. "AC blows warm air and the car struggles to start". They can also **tap to speak** in Hindi or Kannada.
- They land on "Please bring your car in. We'll inspect it, then send your options."
- On the laptop, the booking appears in **Repair orders** within 5 seconds with an **ONLINE BOOKING** and **AWAITING INSPECTION** chip. Open it. "The customer's words are recorded as the Issue. We don't guess parts from them, because the same symptom can have different causes."
- Switch to **Ravi (technician)**: "Once the car is in, the technician decides what it needs." Add a part, then click **Inspection complete**. PartWise can't run before that (with presenter mode off).
- Switch to **Sneha**, **Run PartWise**, **Approve**. The judge's phone turns into their estimate by itself. They choose and earn Green Points.

## 5. Proof it's auditable (20s): Audit Log (dealer admin)
Filter `RO-24817`: rule hits, scores, the AI explanation (with "PII sent to LLM: none"), approval, SMS, the customer's choice, the transfer, the ARC write-back, and the points.

## 6. Dealer control (30s): Rules (dealer admin)
- Open **Rules**: "This is the policy in force, in plain language: safety parts always new, when a recycled part is offered, what matters when comparing, the green-points reward."
- "It's read-only here. Rules are head-office policy, versioned, and change only in the rules file on the server. Store staff can't change them, and neither can the app."

## 7. Business case (40s): Impact Dashboard (advisor or admin)
- 90-day pilot (simulated, labelled as such): tonnes of CO₂ avoided, ₹ lakhs saved for customers, recycled uptake over time.
- **One recommendation, three winners**: customer savings, idle stock turned into sales for the dealer group, and Tekion revenue (per-rooftop subscription plus transfer fees).
- **CO₂ report (CSV)**: "the reporting product for dealer groups and OEMs."

## Close (10s)
"Only Tekion can do this, because ARC already has live stock from every rooftop in one place. PartWise plugs into existing repair orders with no new hardware."

## Extras, only if asked
- **Marketplace** (parts clerk or admin): suppliers and carmaker exchange programmes list stock. On RO-24820, a ReGen Reman Hub water pump appears where no store had one. A 3.6★ supplier is excluded automatically.
- **Photo Grading** (parts clerk or admin): photograph a used part; the AI proposes a grade, rules decide what's allowed, the clerk confirms. A brake part is graded but blocked by the safety rule.
- **ESG Report** (admin): pick a carmaker partner and **Save as PDF**.
- **Idle-stock alert** (advisor): "unsold parts match today's repair orders", collapsed behind **Click here to view**.
- **Recall**: RO-24818's starter motor has an open recall, so it is replaced free.
- **Estimate**: parts + labour + GST, and a "For the dealer" box with margin and idle stock turned into cash.

## If asked
- **Where's the AI?** In three places: it writes the plain-language reason (from decision data only, never personal data, and a guard rejects any ₹ figure not in the data), it transcribes and translates voice notes and customer-page text, and it pre-screens part photos. It runs on a free Groq key in `backend/.env`. Rules and scoring decide, never the LLM, and without a key a written template gives the reason.
- **Do dealers use the customer's description?** "It guides the technician's inspection and is recorded on the repair order. The parts come from the technician, and PartWise only runs after that."
- **Can the advisor disagree?** Yes. Pick another eligible option. A reason is required and audited. Safety and warranty lines are locked.
- **Who can change the rules?** Nobody in the app. The dealer admin can read them. Head office edits the rules file.
- **New scenario live?** Use **New repair order** (advisor): any vehicle, any parts.
- **Is this the whole of ARC?** No. In this demo ARC is simulated with sample repair orders and stock. PartWise only compares and suggests.
