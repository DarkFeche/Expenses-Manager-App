# Expenses Manager App
A native Windows desktop application built with Python and Flet for tracking and analysing personal bank expenses offline. It parses PDF bank statements, categorises transactions automatically via customisable keyword rules, stores records locally in SQLite, and presents monthly visual breakdowns with import history and rollback support.

## Key Features
- **Automated PDF Parsing & Deduplication:** Extracts dated transactions (`EUR`) from PDF bank statements using `pdfplumber` and ignores records on or before the latest stored transaction date.
- **Rule-Based Expense Categorisation:** Maps merchant descriptions to structured categories via a configurable Python dictionary (`CATEGORY_MAP`), separating credit refunds from spending and excluding payment adjustments from monthly consumption views.
- **Interactive Monthly Dashboard:** Filters data by year and month, displays summary KPIs (Total Spent, Average Daily Spend, Top Expense), renders a doughnut chart and daily cash-flow bar chart via `matplotlib` and `flet-charts`, and provides category drill-down tables.
- **Local SQLite Storage & Audit Log:** Persists transactions and import batches in `local_expenses.db` with an import history table, one-click undo for the most recent import, and a full database reset option.
- **Native Windows File Selection:** Uses `tkinter.filedialog` for multi-file PDF selection to avoid platform-specific issues with Flet's `FilePicker` control.

## Tech Stack
- **Language:** Python 3.13
- **UI & Charting:** `flet` (0.80+), `flet-charts`, `matplotlib`, `tkinter`
- **Data & Storage:** `pdfplumber`, `pandas`, `sqlite3`
- **Packaging:** PyInstaller via `flet pack`

## Installation & Setup

### Prerequisites
- Windows 10 or 11
- Python 3.13 (or compatible Python 3 environment) and `pip`
- Git

### 1. Clone the repository
```powershell
git clone [https://github.com/DarkFeche/Expenses-Manager-App.git](https://github.com/DarkFeche/Expenses-Manager-App.git)
cd Expenses-Manager-App
```

### 2. Create and activate a virtual environment
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies
```powershell
pip install flet flet-charts pdfplumber pandas matplotlib
```

### 4. Run the application
```powershell
python app_finanzas_v4.py
```

On first launch, the app automatically creates `local_expenses.db` in the working directory. Open the **Data Management** tab and click **Select PDFs to Import** to load your bank statements.

### Optional: Build a standalone Windows executable
```powershell
pip install pyinstaller
flet pack app_finanzas_v4.py --name "ExpensesManager" --icon "MisGastos.ico"
```

The compiled executable is generated inside the `dist/` directory.

## Privacy Note
Personal SQLite databases (`*.db`), compiled binaries, and exported spreadsheets are excluded from version control via `.gitignore` so financial data stays strictly on the local machine.
