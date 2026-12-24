# Lendestra

**Open-source, self-hosted peer-to-peer lending, in English and Arabic.** Borrowers list loans, lenders fund them in shares, and a double-entry ledger records every cent, on your own server.

> [!NOTE]
> Payments, identity checks and credit scoring are **simulated**. No real money moves, and no document or credit bureau is consulted. Lendestra is not for real money.

![A loan seen by its borrower: what was repaid, the terms, and the schedule](.github/images/loan.png)

[Features](#features) · [Quick start](#quick-start) · [Configuration](#configuration) · [Production](#production) · [How it works](#how-it-works) · [Development](#development)

## Features

- **Borrowing.** A grade from A to E, worked out from declared income, debt, time in the job and history on the platform, with the points shown. The payments can be previewed before the loan is listed.
- **Funding in shares.** Lenders pick loans by grade and term and fund part of one, from $25. A loan is paid out when it is full. If it is cancelled, or is not full after 14 days, everyone gets their money back.
- **Repayment.** Monthly instalments, one late fee after 5 days of grace, default at 90 days, and early payoff without the later interest.
- **Auto-invest.** A lender's rules choose grades, the longest term, the amount per loan, the most to have out, and the cash to keep back.
- **Portfolio and wallet.** What a lender put in, got back and earned, by grade, and a statement with a running balance and CSV download.
- **Admin area.** Identity checks, platform figures, all loans, and the ledger, which can be read but not edited.
- **English and Arabic**, with right-to-left layout. It works on phones and in dark mode.

![A lender's portfolio: totals, figures by grade, and each share](.github/images/portfolio.png)

![The admin overview: fee income, lending volume, and a check of the books](.github/images/admin.png)

| Arabic | A phone, in dark mode |
|---|---|
| <img src=".github/images/arabic.png" alt="The market in Arabic, laid out right to left" width="600"> | <img src=".github/images/phone-dark.png" alt="A loan on a phone in dark mode" width="220"> |

## Quick start

You need [Docker](https://docs.docker.com/get-docker/) with Compose.

```sh
git clone https://github.com/amr-abdeltawab-ahmed/lendestra.git
cd lendestra
cp .env.example .env
for k in SECRET_KEY POSTGRES_PASSWORD; do echo "$k=$(openssl rand -hex 32)"; done >> .env
docker compose up -d --build --wait
```

Open <http://localhost:8000>. To try it with sample loans, run:

```sh
docker compose exec -e DEMO_MODE=1 web python manage.py seed_demo
```

It creates these accounts, with one password that is printed **once**:

| Account | Who it is |
|---|---|
| `staff@example.com` | Staff |
| `lender@example.com`, `lender2@example.com` | Lenders; the second has an auto-invest rule |
| `pending@example.com` | A lender whose identity check is waiting |
| `borrower@example.com` to `borrower5@example.com` | Borrowers |

The sample data includes loans that are open, being repaid, late, repaid and defaulted. It records every entry on the day you run it, although some loans have older due dates.

**Without sample data**, create the first staff account yourself. Borrowers and lenders register on the site, and staff approve their identity.

```sh
docker compose exec web python manage.py createsuperuser
```

## Configuration

Settings are read from `.env`. After a change, run `docker compose up -d`.

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | required | Django's secret, which protects sign-in sessions |
| `POSTGRES_PASSWORD` | required | Password of the bundled database, fixed at its first start |
| `PUBLIC_URL` | `http://localhost:8000` | Address where people open the app. Other host names are refused, apart from `localhost`, `127.0.0.1` and `web` |
| `APP_PORT` | `8000` | Port on this machine; the app listens on `127.0.0.1` only |
| `TRUSTED_PROXIES` | `0` | Number of reverse proxies in front of the app |
| `DEBUG` | `0` | `1` shows Django's error details. Never in production |
| `DEMO_MODE` | `0` | `1` allows `seed_demo` |

If you change `APP_PORT`, change the port in `PUBLIC_URL` too.

The fees (3% of a loan from the borrower, 1% of repayments from the lenders), the limits and the interest rates are constants in [`backend/lending`](backend/lending), not settings.

## Production

- Put the app behind a reverse proxy with HTTPS on the same machine, and set `PUBLIC_URL` to the public `https://` address. Cookies are then marked secure. The proxy must send `X-Forwarded-Proto`, which also turns on HSTS.
- Set `TRUSTED_PROXIES=1` for that proxy, and make sure that it adds `X-Forwarded-For`. With `0`, every visitor seems to come from the proxy, and all of them share one limit of 10 sign-in and registration attempts a minute. Do not count more proxies than there are, or visitors can fake their address and escape the limit.
- Keep `DEMO_MODE=0` and `DEBUG=0`.
- Back up the database, and keep a copy of `.env` somewhere else:

  ```sh
  docker compose exec -T db pg_dump -U lendestra -Fc lendestra > backup.dump
  ```

- To restore a backup, which **replaces** the current data:

  ```sh
  docker compose stop web scheduler
  docker compose exec -T db dropdb -U lendestra lendestra
  docker compose exec -T db createdb -U lendestra lendestra
  docker compose exec -T db pg_restore -U lendestra -d lendestra --exit-on-error < backup.dump
  docker compose up -d --wait
  ```

- To update, back up, then run:

  ```sh
  git pull
  docker compose up -d --build --wait
  ```

  Database migrations run by themselves.
- `GET /health` reports whether the app can reach its database.
- `docker compose exec web python manage.py check_ledger` checks the books and fails if something is wrong.

## How it works

```mermaid
flowchart LR
  Browser[Browser or API client] --> Web[web: site and API]
  Web <--> DB[(PostgreSQL)]
  Scheduler[scheduler] <--> DB
```

One image serves the built React app and the API. The scheduler runs every minute: it closes listings that ran out of time, adds late fees, marks defaults and applies auto-invest rules.

**Can money be created twice?** A simulated deposit is the only way money comes in. Every movement is one ledger entry whose parts add up to zero.

- Deposits, withdrawals, commitments, cancellations, repayments and payoffs carry an `Idempotency-Key`. A repeated request gets the first answer and changes nothing.
- A loan is locked before money moves for it, and accounts are locked in a fixed order, so parallel requests take turns.
- The database itself refuses an unbalanced entry, a change to a written entry, a negative balance (except the account that stands for the outside bank), and a second unsettled loan for one borrower.
- These guards stop mistakes in the app, not someone who has the database password.
- `check_ledger`, also shown on the admin overview, compares balances, escrow and repayments with the entries.

**How are cents split between lenders?** A repayment is divided in proportion to the principal each lender is still owed: late fees, interest and principal each on their own. Everyone first gets the whole cents of their share, and the cents left over go one each to the largest remainders, ties to the earliest commitment. The parts always add up to the payment, and the last payment returns exactly the principal that remains. The 1% servicing fee is rounded once per payment and divided the same way.

**How does sign-in work?** A session cookie that scripts cannot read, and a CSRF token sent with every change. Both cookies are `SameSite=Strict`. A session lasts 8 hours, changing the password signs out other browsers, and each role is checked by the server.

**Built with** Python, Django, Django REST framework, PostgreSQL and Gunicorn; React, TypeScript, Vite, Tailwind CSS and TanStack Query.

## Development

```plaintext
backend/
  config/     settings and URLs
  lending/    views → services → repositories, models, migrations, commands
  locale/     Arabic messages of the server
  tests/      money, permissions, races, calculations
frontend/
  src/        pages, API calls, translations
  e2e/        browser test
```

The images hold a copy of the code, so rebuild after a change: `docker compose up -d --build --wait`.

Run the tests. The first command runs the TypeScript check and the web tests. The second runs the linter, the migration check and the backend tests, on a database of their own.

```sh
docker compose --profile test run --build --rm test-web
docker compose --profile test run --build --rm test
```

For the web app alone, with reloading (needs [Node 24](https://nodejs.org/) and the app running on port 8000):

```sh
cd frontend
npm ci
npm run dev
```

The browser test runs against the running app. It needs a staff account, made with `createsuperuser`, and it leaves two accounts and a repaid loan behind. Put that account's email and password in place of these:

```sh
E2E_STAFF_EMAIL=staff@example.com E2E_STAFF_PASSWORD='the password' docker compose run --rm --build e2e
```

The API is described at <http://localhost:8000/docs/>.

## License

[MIT](LICENSE)
