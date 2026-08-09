# The Shipping Leak Check — ShipPlug

A single page lead magnet built for ShipPlug. A visitor picks a lane, answers 14
questions, gives their details, and gets a six part report that scores four areas,
prices the leak in their own figures, and names the ShipPlug service that closes
each gap. Their answers post back to you as a call prep sheet.

Everything runs client side except lead capture, so the report renders instantly
and no report data is ever stored on the server.

---

## What is in this package

| File | What it is |
| --- | --- |
| `app.py` | Flask web service. Serves the app, captures leads, serves the admin view. |
| `static/index.html` | The whole app. One file, no build step, no dependencies. |
| `requirements.txt` | Flask and gunicorn only. |
| `render.yaml` | Optional Render Blueprint. You can also set the service up by hand using the table below. |
| `.gitignore` | Keeps `leads.jsonl` and the usual noise out of git. |

---

## Deploying to Render

Create a **Web Service**, never a Static Site. The app needs to run Python to
capture leads.

| Setting | Value |
| --- | --- |
| Name | `shipplug-leak-check` |
| Runtime | Python 3 (never Docker) |
| Branch | `main` |
| Root directory | leave blank |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn app:app` |
| Instance type | Starter is enough |
| Health check path | `/healthz` |

### Environment variables

| Key | Required | Why |
| --- | --- | --- |
| `ADMIN_KEY` | Yes | Guards `/admin/leads`. Without it the admin route returns 401 to everyone, including you. Use a long random string. |
| `ANTHROPIC_API_KEY` | No | Reserved slot. This build has no AI endpoints, but every Navvai service carries it so nothing has to be added later. |
| `LEAD_WEBHOOK_URL` | No | If set, every lead is also posted as JSON to this URL. Point it at Zapier, Make or a Slack workflow. A webhook failure never blocks lead capture. |

### Pushing it up

```bash
git init
git add .
git commit -m "Shipping Leak Check"
git remote add origin git@github.com:YOUR-ORG/shipplug-leak-check.git
git push -u origin main
```

Then point the Render service at the repo. Every push to `main` redeploys.

---

## Routes

| Route | Method | What it does |
| --- | --- | --- |
| `/` | GET | The app. |
| `/healthz` | GET | Returns `ok`. Render pings this. |
| `/api/lead` | POST | Captures a completed check. Returns 400 without an email. |
| `/admin/leads?key=…` | GET | Every lead as JSON, newest first. |
| `/admin/leads?key=…&format=text` | GET | The same leads as call prep sheets. This is the one to open before a call. |

---

## Reading the leads

Open `/admin/leads?key=YOUR_ADMIN_KEY&format=text`. Each lead prints as a prep
sheet: who they are, their lane, their verdict and weakest area, all four area
scores, their carrier spend, the annual leak range, their stated goal, their
first move, then every question with what they tapped and anything they typed in
their own words.

**Where leads actually live.** Render wipes the disk on every deploy, so
`leads.jsonl` is a convenience for the current instance only. The durable record
is the log line, which is printed to stdout and appears in the Render logs for
every capture:

```
LEAD 2026-08-10T09:14:22+00:00 | Nick DiNatale | nick@shipplug.com | ShipPlug | weakest Refund capture 3.7 | mid 42288 | first move: Turn every late delivery into a claim
```

If you want leads somewhere permanent, set `LEAD_WEBHOOK_URL` and let Zapier or
Make write them to a sheet or your CRM. That is the intended path.

---

## Running it locally

```bash
pip install -r requirements.txt
ADMIN_KEY=local gunicorn app:app --bind 127.0.0.1:8000
```

Then open `http://127.0.0.1:8000`.

You can also just double click `static/index.html` and open it straight from
disk. The app detects that it is not being served and says so at the top of the
report, rather than pretending answers were sent somewhere.

---

## What to change before it goes live

Everything below is deliberately unfinished. None of it stops the app working.

1. **Email delivery is not wired.** The report tells the reader plainly that
   nothing has been sent to their inbox, and the "Email me this report" button
   opens a draft in their own mail app. To send it properly you need a mail
   provider (Resend is what Navvai uses elsewhere) and a verified sending domain.
2. **The booking button** points at `https://www.shipplug.com/`. Swap it for the
   real booking link. It appears once, in the closing block of the report.
3. **Three stated planning values.** These are the only numbers in the whole
   report that are not the reader's own, and each one is named as an assumption
   where it is used:
   - the service failure rate in Part 2, default 3%, with its own slider
   - the recovery shares behind the trajectory chart in Part 5: 15% by day 30,
     35% by day 60, 55% by day 90
   - the "speed" input in the Part 4 ranking, which is set per move rather than
     from the reader's answers
   ShipPlug should replace the failure rate with whatever their own book actually
   shows. It is the single figure most worth their own number.
4. **The demo note** in the closing block explains that download, print and email
   are real but that sending is not switched on. Delete that paragraph once
   email is live.
5. **Currency.** Four currencies are offered on the money questions and nothing
   is converted between them, because the check should never invent an exchange
   rate. Drop the ones ShipPlug does not sell into.

---

## Things worth knowing about how it behaves

- **Nothing is invented.** Every money figure comes from what the visitor tapped
  or typed, and the arithmetic is printed on the page next to the answer that fed
  it. Where a number cannot be honestly priced, the report shows a count instead
  and states which inputs are missing.
- **Typed answers are quoted, never scored.** Every question carries an "or
  answer in your own words" box. A typed figure on a money question is used as
  their number. A typed answer on a scored question is quoted word for word in
  the report and receipts, and never moves a score.
- **The verdict follows the weakest area, never the average.** Every derived
  number in the report uses that same rule.
- **No ShipPlug prices appear anywhere in the report.** That is deliberate. The
  report shows value and hands the pricing conversation to a person.
- **The report is generated in the browser and never stored.** Download saves a
  real static copy, print works, and the live sliders are stripped from a saved
  copy because they would be dead in a static file.
