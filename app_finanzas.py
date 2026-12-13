import flet as ft
import flet_charts as fch
import pdfplumber
import pandas as pd
import matplotlib.pyplot as plt
import re
import sqlite3
from datetime import datetime
import logging
import os
import tkinter as tk
from tkinter import filedialog

# --- CONFIGURATION & PLOT SETTINGS ---
plt.rcParams['figure.dpi'] = 100
plt.rcParams['savefig.dpi'] = 100

logging.getLogger("pdfminer").setLevel(logging.ERROR)

DB_NAME = 'local_expenses.db'

# --- BUSINESS LOGIC (MAPPING) EN-GB ---
CATEGORY_MAP = {
    'Groceries': ['TALHOS', 'CONTINENTE', 'PINGO DOCE', 'MERCADONA', 'LIDL', 'AUCHAN', 'FROIZ', 'MINIPRECO', 'EL CORTE INGLES', 'INTERMARCHE'],
    'Petrol': ['REPSOL', 'GALP', 'BP', 'CEPSA', 'PETROPRIX', 'PRIO', 'MAXIPOSTO', 'AUCHAN ENERGY'],
    'Transport': ['UBER', 'BOLT', 'STCP', 'METRO', 'CP ', 'COMBOIOS', 'ANDANTE'],
    'Dining/Going Out': ['CAFE', 'RESTAURANTE', 'MCDONALDS', 'BURGER', 'KFC', 'CITYWOK', 'PADARIA', 'CONFEITARIA', 'DOMUS PANIS', 'ITALIAN REPUBLIC', 'SABOR GAUCHO', 'BRASILEIRAO', 'ARCADIA', 'GARRAFEIRA', 'QUIOSQUE', 'ROULOTE', 'BAR ', 'BEER KINGDOM', 'LA PATILLA', 'SANTIAGO'],
    'Online Shopping': ['AMAZON', 'AMZN', 'ALIEXPRESS', 'TEMU', 'EBAY', 'PAYPAL', 'HIPAY', 'DRCLICK', 'MBWAY'],
    'Services/Subscriptions': ['NETFLIX', 'SPOTIFY', 'GOOGLE', 'APPLE', 'DISNEY', 'AMAZON PRIME', 'NOS', 'ALTICE'],
    'Clothing/Accessories': ['ZARA', 'H&M', 'BERSHKA', 'MANGO', 'STRADIVARIUS', 'PULL&BEAR', 'NIKE', 'ADIDAS', 'SPORT ZONE', 'DECATHLON', 'PRIMARK', 'CORTEFIEL', 'LEFTIES', 'CORTELLEZ', 'SHEIN', 'TOMMY HILFIGER', 'MINISO', 'PARFOIS'],
    'Leisure/Entertainment': ['CINEMA', 'TEATRO', 'CONCIERTO', 'EVENTO', 'CASA DA MUSICA', 'SOULD PARK', 'KARTING', 'PISCINA'],
    'Technology': ['SAMSUNG', 'XIAOMI', 'LENOVO', 'HP', 'FNAC', 'WORTEN', 'PC DIGA'],
    'Education': ['COURSERA', 'EDX', 'UNIVERSIDAD', 'CURSO', 'UDEMY'],
    'Finance/Fees': ['BANCO', 'SEGURO', 'INVERSION', 'CRÉDITO', 'COMISSÃO', 'JUROS', 'IMPOSTO'],
    'Travel': ['AIRBNB', 'BOOKING', 'HOTEL', 'RYANAIR', 'TAP AIR PORTUGAL', 'EASYJET'],
    'Telecoms/Internet': ['MEO', 'VODAFONE', 'LYCAMOBILE', 'WOO'],
    'Health/Care': ['FARMACIA', 'SOLINCA', 'BIG BOSS', 'WELLS', 'HOLMES PLACE'],
    'Home': ['BCM BRICOLAGE', 'HOME PLANET', 'IKEA', 'LEROY', 'MAXMAT', 'ESPACO CASA', 'BAZAR'],
    'Administrative/Bureaucracy': ['CÂMARA', 'AUTORIDADE', 'GOVERNO', 'SERVIÇO PÚBLICO', 'REGISTO', 'NOTÁRIO', 'CARTÓRIO', 'SEF', 'AIMA', 'IMT', 'DGT', 'SEGURANÇA SOCIAL', 'PAPELARIA'],
    'Payments/Adjustments': ['PAGAMENTO', 'AMORTIZACAO', 'DEVOLUCAO', 'PAG.SERV.CREDITO', 'TRANSFERENCIA'],
    'Work Consumables': ['N VENDING'],
    'Vehicle': ['MECÁNICO', 'ESTACIONAMENTO', 'LAVAGEM', 'PEÇAS AUTO', 'INSPEÇÃO', 'SEGURO AUTO', 'RECAUCHUTAGEM'],
}


def categorise_expense(description):
    desc_upper = description.upper()
    for category, keywords in CATEGORY_MAP.items():
        for keyword in keywords:
            if keyword in desc_upper:
                return category
    return 'Other'

# --- DATABASE MANAGEMENT ---


def initialise_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            description TEXT,
            amount REAL,
            category TEXT,
            month_str TEXT,
            import_id INTEGER
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS import_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            records_added INTEGER,
            source_file TEXT
        )
    ''')
    conn.commit()
    conn.close()


def get_latest_date():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT MAX(date) FROM transactions")
    row = cursor.fetchone()
    result = row[0] if row else None
    conn.close()
    return result


def save_to_db(df, file_name):
    if df.empty:
        return 0
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    timestamp_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute('''
        INSERT INTO import_logs (timestamp, records_added, source_file) 
        VALUES (?, ?, ?)
    ''', (timestamp_now, len(df), file_name))
    import_id = cursor.lastrowid

    for _, row in df.iterrows():
        cursor.execute('''
            INSERT INTO transactions (date, description, amount, category, month_str, import_id)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (row['Date'].strftime('%Y-%m-%d'), row['Description'], row['Amount'], row['Category'], row['Month_Str'], import_id))

    conn.commit()
    conn.close()
    return len(df)


def process_pdf(pdf_path):
    data = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text:
                continue

            pattern = re.compile(
                r'(\d{4}-\d{2}-\d{2})(.*?)(\d{1,3}(?:[.,]\d{3})*[.,]\d{2})\s*EUR', re.DOTALL)
            for match in pattern.finditer(text):
                date, description, amount = match.groups()
                description = re.sub(
                    r'\s+', ' ', description.replace('\n', ' ').strip())
                amount_clean = float(amount.replace('.', '').replace(',', '.'))

                if 'DEVOLUCAO' in description.upper() or 'AJUSTE A CREDITO' in description.upper() or 'DEVOLUÇÃO' in description.upper():
                    amount_clean *= -1

                category = categorise_expense(description)
                data.append({'Date': date, 'Description': description,
                            'Amount': amount_clean, 'Category': category})

    df = pd.DataFrame(data)
    if not df.empty:
        df['Date'] = pd.to_datetime(df['Date'])
        df['Month_Str'] = df['Date'].dt.strftime('%Y-%m')
    return df

# --- FLET APPLICATION CLASS ---


class FinancialApp:
    def __init__(self, page: ft.Page):
        self.page = page
        self.page.title = "Financial Manager 4.1 - DarkFecheApp"
        self.page.theme_mode = ft.ThemeMode.LIGHT
        self.page.padding = 20
        self.page.bgcolor = "#F4F6F9"
        self.page.window.maximized = True

        initialise_db()

        self.current_df = pd.DataFrame()
        self.selected_month = None

        self.build_ui()
        self.load_dropdown_data()
        self.load_logs_data()  # 🛠️ Cargamos el historial al arrancar

    def show_snackbar(self, text, color="green"):
        snack = ft.SnackBar(ft.Text(text), bgcolor=color)
        self.page.overlay.append(snack)
        snack.open = True
        self.page.update()

    def build_ui(self):
        self.year_dropdown = ft.Dropdown(
            label="Select Year", width=200, on_select=self.on_year_change)
        self.month_dropdown = ft.Dropdown(
            label="Select Month", width=200, on_select=self.on_month_change)

        self.total_spent_text = ft.Text(
            "€ 0.00", size=28, weight=ft.FontWeight.BOLD, color="#2C3E50")
        self.avg_daily_text = ft.Text(
            "€ 0.00", size=20, weight=ft.FontWeight.BOLD, color="#3498DB")
        self.top_category_text = ft.Text(
            "-", size=20, weight=ft.FontWeight.BOLD, color="#E74C3C")

        kpi_row = ft.Row([
            ft.Card(content=ft.Container(padding=20, content=ft.Column(
                [ft.Text("Total Spent", color=ft.Colors.GREY_500), self.total_spent_text]))),
            ft.Card(content=ft.Container(padding=20, content=ft.Column(
                [ft.Text("Avg. Daily Spend", color=ft.Colors.GREY_500), self.avg_daily_text]))),
            ft.Card(content=ft.Container(padding=20, content=ft.Column(
                [ft.Text("Top Expense", color=ft.Colors.GREY_500), self.top_category_text]))),
        ], alignment=ft.MainAxisAlignment.START)

        self.charts_container = ft.Container(content=ft.Text(
            "Please select a month to view charts.", color=ft.Colors.GREY_400), height=350)

        self.summary_table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Category")),
                ft.DataColumn(ft.Text("Amount (€)"), numeric=True),
                ft.DataColumn(ft.Text("%"), numeric=True),
            ],
            rows=[],
        )

        self.drilldown_table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Date")),
                ft.DataColumn(ft.Text("Merchant")),
                ft.DataColumn(ft.Text("Amount (€)"), numeric=True),
            ],
            rows=[],
        )

        tables_row = ft.Row(
            controls=[
                ft.Column([ft.Text("📊 Category Summary", size=18, weight=ft.FontWeight.BOLD),
                          self.summary_table], expand=1, scroll=ft.ScrollMode.AUTO),
                ft.Column([ft.Text("🔍 Transaction Details", size=18, weight=ft.FontWeight.BOLD),
                          self.drilldown_table], expand=1, scroll=ft.ScrollMode.AUTO)
            ],
            vertical_alignment=ft.CrossAxisAlignment.START
        )

        dashboard_view = ft.Column([
            ft.Row([self.year_dropdown, self.month_dropdown]),
            kpi_row,
            ft.Divider(),
            self.charts_container,
            ft.Divider(),
            tables_row
        ], scroll=ft.ScrollMode.AUTO, expand=True)

        # 🛠️ NUEVO: UI del Historial
        self.logs_table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text("Date & Time")),
                ft.DataColumn(ft.Text("Source File")),
                ft.DataColumn(ft.Text("Records Added")),
            ],
            rows=[],
        )
        self.btn_undo = ft.Button(
            "Undo Last Import", icon=ft.Icons.UNDO, on_click=self.undo_last_import, disabled=True)

        mgmt_view = ft.Column([
            ft.Text("📥 Import Bank Statements",
                    size=20, weight=ft.FontWeight.BOLD),
            ft.Text("Select your PDF bank statements. The system will automatically ignore duplicates based on your last import date.", color=ft.Colors.GREY_600),
            ft.Button("Select PDFs to Import",
                      icon=ft.Icons.UPLOAD_FILE, on_click=self.on_file_picked),

            ft.Divider(),

            ft.Text("📜 Import History", size=20, weight=ft.FontWeight.BOLD),
            self.logs_table,
            self.btn_undo,

            ft.Divider(),

            ft.Text("⚠️ Danger Zone", size=20,
                    weight=ft.FontWeight.BOLD, color=ft.Colors.RED_600),
            ft.Button("Clear Database", icon=ft.Icons.DELETE_FOREVER, bgcolor=ft.Colors.RED_100,
                      color=ft.Colors.RED_700, on_click=self.clear_database)
        ], scroll=ft.ScrollMode.AUTO)

        tab_bar = ft.TabBar(
            tabs=[
                ft.Tab(label="📈 Monthly Dashboard"),
                ft.Tab(label="⚙️ Data Management"),
            ]
        )

        tab_view = ft.TabBarView(
            expand=True,
            controls=[
                ft.Container(content=dashboard_view, padding=20),
                ft.Container(content=mgmt_view, padding=20),
            ]
        )

        self.tabs = ft.Tabs(
            length=2,
            selected_index=0,
            expand=True,
            content=ft.Column([tab_bar, tab_view], expand=True)
        )
        self.page.add(self.tabs)

    def load_dropdown_data(self):
        conn = sqlite3.connect(DB_NAME)
        years = pd.read_sql_query(
            "SELECT DISTINCT SUBSTR(month_str, 1, 4) as year FROM transactions ORDER BY year DESC", conn)
        conn.close()

        if not years.empty:
            self.year_dropdown.options = [
                ft.dropdown.Option(key=str(y), text=str(y)) for y in years['year']]
            self.year_dropdown.value = str(years['year'].iloc[0])
            self.on_year_change(None)
        self.page.update()

    # 🛠️ NUEVO: Función para cargar el historial
    def load_logs_data(self):
        conn = sqlite3.connect(DB_NAME)
        logs = pd.read_sql_query(
            "SELECT id, timestamp, source_file, records_added FROM import_logs ORDER BY id DESC LIMIT 5", conn)
        conn.close()

        self.logs_table.rows.clear()
        if not logs.empty:
            self.btn_undo.disabled = False
            for _, row in logs.iterrows():
                self.logs_table.rows.append(
                    ft.DataRow(cells=[
                        ft.DataCell(ft.Text(row['timestamp'])),
                        ft.DataCell(ft.Text(row['source_file'])),
                        ft.DataCell(ft.Text(str(row['records_added']))),
                    ])
                )
        else:
            self.btn_undo.disabled = True
        self.page.update()

    # 🛠️ NUEVO: Función para deshacer la última importación
    def undo_last_import(self, e):
        conn = sqlite3.connect(DB_NAME)
        logs = pd.read_sql_query(
            "SELECT id FROM import_logs ORDER BY id DESC LIMIT 1", conn)
        if not logs.empty:
            last_id = logs.iloc[0]['id']
            cursor = conn.cursor()
            cursor.execute(
                f"DELETE FROM transactions WHERE import_id = {last_id}")
            cursor.execute(f"DELETE FROM import_logs WHERE id = {last_id}")
            conn.commit()
            self.show_snackbar("↩️ Last import undone successfully.", "blue")
        conn.close()

        self.load_dropdown_data()
        self.load_logs_data()

    def on_year_change(self, e):
        conn = sqlite3.connect(DB_NAME)
        months = pd.read_sql_query(
            f"SELECT DISTINCT month_str FROM transactions WHERE month_str LIKE '{self.year_dropdown.value}-%' ORDER BY month_str DESC", conn)
        conn.close()

        self.month_dropdown.options = [
            ft.dropdown.Option(key=str(m), text=str(m)) for m in months['month_str']]

        if not months.empty:
            self.month_dropdown.value = str(months['month_str'].iloc[0])
            self.on_month_change(None)
        else:
            self.month_dropdown.value = None
        self.page.update()

    def on_month_change(self, e):
        if not self.month_dropdown.value:
            return

        conn = sqlite3.connect(DB_NAME)
        self.current_df = pd.read_sql_query(
            f"SELECT * FROM transactions WHERE month_str = '{self.month_dropdown.value}' AND category NOT IN ('Payments/Adjustments')", conn)
        conn.close()

        if self.current_df.empty:
            self.show_snackbar(
                "No consumable expenses found for this month.", "orange")
            return

        self.current_df['Date'] = pd.to_datetime(self.current_df['date'])
        self.current_df['Amount'] = self.current_df['amount']
        self.current_df['Category'] = self.current_df['category']
        self.current_df['Description'] = self.current_df['description']

        self.update_dashboard_visuals()

    def update_dashboard_visuals(self):
        total = self.current_df['Amount'].sum()
        by_category = self.current_df.groupby(
            'Category')['Amount'].sum().sort_values(ascending=False)
        by_day = self.current_df.groupby(self.current_df['Date'].dt.day)[
            'Amount'].sum()

        self.total_spent_text.value = f"€ {total:,.2f}"
        self.avg_daily_text.value = f"€ {(total / len(by_day) if not by_day.empty else 0):,.2f}"
        self.top_category_text.value = f"{by_category.index[0]}" if not by_category.empty else "-"

        fig, (ax_pie, ax_bar) = plt.subplots(1, 2, figsize=(10, 4))
        fig.patch.set_facecolor('#F4F6F9')

        pie_data = by_category[by_category > 0]
        if not pie_data.empty:
            colours = ['#3498db', '#e74c3c', '#2ecc71', '#f1c40f',
                       '#9b59b6', '#34495e', '#16a085', '#e67e22']
            # 🛠️ FIX: Agregado pctdistance=0.82 para que el texto quede centrado en el color
            wedges, texts, autotexts = ax_pie.pie(pie_data, autopct=lambda p: (
                '%1.1f%%' % p) if p > 3 else '', startangle=140, colors=colours, pctdistance=0.82, textprops=dict(color="white", weight='bold'))
            ax_pie.add_artist(plt.Circle((0, 0), 0.65, fc='#F4F6F9'))
            ax_pie.set_title('Expense Distribution', fontweight='bold')
        else:
            ax_pie.text(0.5, 0.5, "Only refunds found.",
                        ha='center', va='center')
            ax_pie.axis('off')

        if not by_day.empty:
            ax_bar.bar(by_day.index, by_day.values, color='#21618C',
                       edgecolor='#1B4F72', alpha=0.9)
            ax_bar.axhline(by_day.mean(), color='#C0392B',
                           linestyle='--', linewidth=2, label='Average')
            ax_bar.set_xticks(by_day.index)
            ax_bar.tick_params(axis='x', labelsize=8)
            ax_bar.set_title('Daily Cash Flow', fontweight='bold')
            ax_bar.grid(axis='y', linestyle='--', alpha=0.3)

        plt.tight_layout()
        self.charts_container.content = fch.MatplotlibChart(
            figure=fig, expand=True)

        self.summary_table.rows.clear()
        for cat, amount in by_category.items():
            pct = (amount / total * 100) if total != 0 else 0
            row = ft.DataRow(
                cells=[
                    ft.DataCell(ft.Text(cat)),
                    ft.DataCell(ft.Text(f"€ {amount:,.2f}")),
                    ft.DataCell(ft.Text(f"{pct:.1f}%")),
                ],
                on_select_change=lambda e, category=cat: self.on_category_select(
                    category),
                selected=False
            )
            self.summary_table.rows.append(row)

        self.drilldown_table.rows.clear()
        self.page.update()

    def on_category_select(self, category):
        detail_df = self.current_df[self.current_df['Category'] == category].sort_values(
            'Date', ascending=False)
        self.drilldown_table.rows.clear()

        for _, row in detail_df.iterrows():
            self.drilldown_table.rows.append(
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(row['Date'].strftime('%d/%m/%Y'))),
                        ft.DataCell(ft.Text(row['Description'])),
                        ft.DataCell(ft.Text(f"€ {row['Amount']:,.2f}")),
                    ]
                )
            )
        self.page.update()

    def on_file_picked(self, e):
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)

        file_paths = filedialog.askopenfilenames(
            title="Select PDFs to Import",
            filetypes=[("PDF Files", "*.pdf")]
        )
        root.destroy()

        if not file_paths:
            return

        latest_date_str = get_latest_date()
        total_added = 0

        for path in file_paths:
            file_name = os.path.basename(path)

            df_new = process_pdf(path)
            if not df_new.empty:
                if latest_date_str:
                    df_new = df_new[df_new['Date'] >
                                    pd.to_datetime(latest_date_str)]
                total_added += save_to_db(df_new, file_name)

        if total_added > 0:
            self.show_snackbar(
                f"✅ Success! Added {total_added} new records.", "green")
            self.load_dropdown_data()
            self.load_logs_data()  # 🛠️ Actualiza historial tras importar
        else:
            self.show_snackbar(
                "⚠️ No new records found. Duplicates ignored.", "orange")

    def clear_database(self, e):
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute("DROP TABLE IF EXISTS transactions")
        cursor.execute("DROP TABLE IF EXISTS import_logs")
        conn.commit()
        conn.close()
        initialise_db()

        self.show_snackbar(
            "Database wiped successfully. Please restart the app or upload new data.", "red")

        self.summary_table.rows.clear()
        self.drilldown_table.rows.clear()
        self.charts_container.content = ft.Text(
            "No data.", color=ft.Colors.GREY_400)

        self.load_dropdown_data()
        self.load_logs_data()  # 🛠️ Limpia historial
        self.page.update()


def main(page: ft.Page):
    app = FinancialApp(page)


if __name__ == "__main__":
    ft.run(main)
