# Document Verification Platform

Applicants register, upload identity, address, and education documents, and submit the application. A worker reads each file and prepares it for review. An examiner verifies or rejects every document and makes the final decision. Automation never approves or rejects a person.

## What you need

- Python 3.11 or newer
- Node.js 20 or newer
- MongoDB running at `mongodb://localhost:27017`
- RabbitMQ running at `amqp://guest:guest@localhost:5672/`

On a Mac with Homebrew:

```bash
brew install mongodb-community rabbitmq
brew services start mongodb-community
brew services start rabbitmq
```

RabbitMQ’s management page is [http://localhost:15672](http://localhost:15672). The local sign-in is `guest` / `guest`.

If RabbitMQ is not running, the API keeps each job in MongoDB and the worker processes that list instead.

## 1. Start the API

From the `backend` directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pip install -r ../worker/requirements.txt
cp .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The API is at [http://127.0.0.1:8000](http://127.0.0.1:8000). Interactive docs are at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) unless `ENVIRONMENT=production`.

Check it:

```bash
curl http://127.0.0.1:8000/api/v1/health
```

The first successful MongoDB connection creates the examiner account from `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `backend/.env`.

Local defaults:

- Email: `admin@example.com`
- Password: `ChangeMe123!`

Change those values, and `JWT_SECRET`, before anyone else can reach the machine. Production refuses to start with the default password.

`ENVIRONMENT=local` or `development` stores uploads on this machine in `backend/data/documents`. Any other environment uses S3 and needs `AWS_S3_BUCKET`, `AWS_ACCESS_KEY_ID`, and `AWS_SECRET_ACCESS_KEY`. Set `STORAGE_BACKEND=local` or `STORAGE_BACKEND=s3` when you want to override that choice.

## 2. Start the worker

Open a second terminal. From the `worker` directory, using the backend virtualenv:

```bash
source ../backend/.venv/bin/activate
python -m app.main
```

The worker consumes the `document.process` queue. It reads text from digital PDFs with PyMuPDF. Install PaddleOCR in the same virtualenv when you also need to read scanned PDFs or images. AI explanations run when `GEMINI_API_KEY` or `OPENAI_API_KEY` is set (controlled by `AI_PROVIDER=auto|gemini|openai|none`) and a document needs an extra explanation.

## 3. Start the website

Open a third terminal. From the `frontend` directory:

```bash
npm install
cp .env.example .env
npm run dev -- --host 127.0.0.1 --port 5173
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). `frontend/.env` should keep `VITE_API_BASE_URL=http://127.0.0.1:8000`.

## Pages

| Address | Who uses it |
| --- | --- |
| [http://127.0.0.1:5173/register](http://127.0.0.1:5173/register) | Applicant registration: name, email, country code, mobile number, and password |
| [http://127.0.0.1:5173/login](http://127.0.0.1:5173/login) | Applicant sign-in |
| [http://127.0.0.1:5173/](http://127.0.0.1:5173/) | Upload documents, remove a file, then submit the application |
| [http://127.0.0.1:5173/application](http://127.0.0.1:5173/application) | The applicant’s status |
| [http://127.0.0.1:5173/admin/login](http://127.0.0.1:5173/admin/login) | Examiner sign-in. There is no examiner registration |
| [http://127.0.0.1:5173/admin/applications](http://127.0.0.1:5173/admin/applications) | Examiner list. Click a row to open the file |
| [http://127.0.0.1:5173/system](http://127.0.0.1:5173/system) | API and MongoDB health |

An Indian mobile number is 10 digits and starts with 6, 7, 8, or 9. Choose the country code separately. Do not type `+91` again in the mobile field.

## How a document moves

1. The applicant registers, signs in, and starts an application.
2. They upload PDF, JPG, or PNG files. Identity and address allow one file each. Education allows more than one.
3. The worker reads the file. A finished file shows **Ready** and stays with the applicant.
4. The applicant clicks **Submit application**. The file then shows **Needs review** and the application shows **Under review**.
5. The examiner opens the record, previews the original file, verifies or rejects each document, and records the final decision.
6. The application can be approved only after every document is verified.

`FAILED` means the file could not be read. It is not a rejection. Remove that file and upload another one before submitting.

## Tests

Backend, from the `backend` directory with the virtualenv active:

```bash
pytest
```

Worker, from the `worker` directory:

```bash
pytest
```

Frontend, from the `frontend` directory:

```bash
npm run lint
npm run build
```

The backend review test uses the local MongoDB and skips when MongoDB is down.
