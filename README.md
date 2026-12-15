# FoodSave — Food Waste Reporting & Donation System

A beginner-friendly Flask + SQLite academic project. It supports donor, NGO/volunteer and administrator roles.

## Features
- Registration and login with hashed passwords
- Role-based dashboards
- Donors can publish surplus-food listings
- NGOs can browse and request available donations; listings stay visible to other NGOs until a donor accepts one request
- Donors can accept/reject requests
- Donor/NGO can update collection and completion status
- Admin can monitor users, listings and request statistics
- SQLite relational database with User, FoodListing, DonationRequest and Collection tables

## Requirements
- Python 3.10+
- VS Code (recommended)

## Run on Windows (PowerShell)
1. Extract the ZIP.
2. Open the extracted `foodsave_project` folder in VS Code.
3. Open Terminal → New Terminal.
4. Create a virtual environment:
   ```powershell
   py -m venv .venv
   ```
5. Activate it:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
   If PowerShell blocks activation, run this once in that terminal:
   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   ```
6. Install Flask:
   ```powershell
   py -m pip install -r requirements.txt
   ```
7. Start the app:
   ```powershell
   py app.py
   ```
8. Open http://127.0.0.1:5000 in your browser.

## Local demo administrator
- Email: `admin@foodsave.local`
- Password: `Admin@123`

Change this demo password and set a strong `SECRET_KEY` before any deployment. This is an academic prototype, not a production food-safety or logistics service.

## Important note when updating an older copy
If you already ran an earlier FoodSave version, replace the project files with this updated version and restart the Flask app. Existing donations marked `Requested` by the older version will now appear on NGO dashboards again, provided their expiry time has not passed. Your existing `foodsave.db` data does not need to be deleted.

## First demo walkthrough
1. Register a donor account.
2. Log in as donor and create a food listing.
3. Register an NGO/volunteer account in another browser/incognito window.
4. Log in as NGO, request the listing.
5. Log back in as donor and accept the request.
6. Mark the donation collected, then completed.
7. Log in with the demo admin account to view the system overview.

## Project structure
```text
foodsave_project/
├── app.py
├── requirements.txt
├── README.md
├── foodsave.db       # created automatically on first run
├── templates/
└── static/
```


## New community features (December 2026)
- Chart.js analytics on the homepage and role dashboards. An internet connection is needed to load Chart.js from its CDN.
- Community directory: admins see all donors and NGOs; donors see NGOs/volunteers; NGOs see donors.
- Private one-to-one messaging between donor and NGO/volunteer accounts. Open Community, choose a member, then select Message.
- Fictional demo accounts and sample food listings are added automatically on first launch. All sample listing descriptions are labelled [DEMO DATA].

### Demo accounts
All demo accounts use password `Demo@123`:
- Donor: `aarav@foodsave.demo`
- Donor: `meera@foodsave.demo`
- Donor: `kabir@foodsave.demo`
- NGO: `ananya@foodsave.demo`
- NGO: `rohan@foodsave.demo`
- NGO: `sana@foodsave.demo`

Admin login remains `admin@foodsave.local` with password `Admin@123`. Change all demo credentials before any public deployment.

When updating an existing installation, keep `foodsave.db` in the project folder. The app adds the messaging table automatically when it starts.
