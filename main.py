"""
main.py
-------
Windows desktop application using PyQt5.

Features:
- Search tab:
  - Keyword search + year range
  - Max results (50–1000) user-controlled
  - Fetch from open sources (arXiv + PubMed implemented)
  - Show results in a table
  - Open links in browser on click
  - Export to CSV or BibTeX
- History tab:
  - See previous searches
  - Reload old results
  - Delete search or clear all history
- SQLite for data storage
- Dark mode / light mode toggle
- Background thread for search (no "Not Responding")
- "Hacker-style" log console + total results label

How to run:
-----------
1. Install dependencies:
   pip install PyQt5 requests

2. Make sure `api_client.py` and `database.py` are in the same folder.

3. Run:
   python main.py
"""

import sys
import csv
import webbrowser
from typing import List, Dict

from PyQt5.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QTabWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLineEdit,
    QLabel,
    QSpinBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QMessageBox,
    QListWidget,
    QListWidgetItem,
    QFileDialog,
    QCheckBox,
    QPlainTextEdit,
)
from PyQt5.QtCore import Qt, pyqtSignal, QThread

from api_client import search_all_sources, Paper
from database import Database


# ---------------------- Worker Thread ---------------------- #

class SearchWorker(QThread):
    finished = pyqtSignal(object, str)   # results, message
    error = pyqtSignal(str)
    progress = pyqtSignal(str)

    def __init__(self, keywords: str, year_from: int, year_to: int, max_results: int, parent=None):
        super().__init__(parent)
        self.keywords = keywords
        self.year_from = year_from
        self.year_to = year_to
        self.max_results = max_results

    def run(self):
        try:
            self.progress.emit(">> Booting search engine...")
            self.progress.emit(f">> Query: '{self.keywords}' | Years: {self.year_from}-{self.year_to}")
            self.progress.emit(">> Contacting open-access sources (arXiv, PubMed)...")
            results = search_all_sources(self.keywords, self.year_from, self.year_to, self.max_results)
            self.progress.emit(">> Aggregating & cleaning results...")
            msg = f"Search complete. Found {len(results)} papers."
            self.finished.emit(results, msg)
        except Exception as e:
            self.error.emit(str(e))


# ---------------------- Main Window ---------------------- #

class ResearchPaperApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Free Research Paper Finder")
        self.resize(1100, 700)

        self.db = Database()

        self.current_results: List[Paper] = []
        self.current_search_id = None

        self.dark_mode = False
        self.search_worker: SearchWorker | None = None

        self._setup_ui()
        self._load_history()
        self.apply_light_theme()

    # ---------------------- UI Setup ---------------------- #

    def _setup_ui(self):
        tabs = QTabWidget()
        self.setCentralWidget(tabs)

        # --- Search Tab --- #
        search_tab = QWidget()
        search_layout = QVBoxLayout(search_tab)

        # Top controls
        input_layout = QHBoxLayout()

        # Keywords
        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText("Enter keywords or topic (e.g. deep learning, big data, NLP)")
        input_layout.addWidget(QLabel("Keywords:"))
        input_layout.addWidget(self.keyword_input)

        # Year range
        self.year_from_input = QSpinBox()
        self.year_from_input.setRange(1900, 2100)
        self.year_from_input.setValue(2020)

        self.year_to_input = QSpinBox()
        self.year_to_input.setRange(1900, 2100)
        self.year_to_input.setValue(2025)

        input_layout.addWidget(QLabel("From year:"))
        input_layout.addWidget(self.year_from_input)
        input_layout.addWidget(QLabel("To year:"))
        input_layout.addWidget(self.year_to_input)

        # Max results
        self.max_results_input = QSpinBox()
        self.max_results_input.setRange(50, 1000)
        self.max_results_input.setValue(200)
        input_layout.addWidget(QLabel("Max results:"))
        input_layout.addWidget(self.max_results_input)

        # New / Clear button
        self.new_search_button = QPushButton("New / Clear")
        self.new_search_button.clicked.connect(self.on_new_search_clicked)
        input_layout.addWidget(self.new_search_button)

        # Search button
        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self.on_search_clicked)
        input_layout.addWidget(self.search_button)

        # Dark mode toggle
        self.dark_mode_checkbox = QCheckBox("Dark mode")
        self.dark_mode_checkbox.stateChanged.connect(self.on_theme_toggled)
        input_layout.addWidget(self.dark_mode_checkbox)

        search_layout.addLayout(input_layout)

        # Results table
        self.results_table = QTableWidget()
        self.results_table.setColumnCount(7)
        self.results_table.setHorizontalHeaderLabels(
            ["Title", "Authors", "Year", "Source", "Abstract", "Page Link", "PDF Link"]
        )
        self.results_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.results_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.results_table.setSelectionMode(QTableWidget.SingleSelection)
        self.results_table.cellDoubleClicked.connect(self.on_result_double_clicked)

        self.results_table.horizontalHeader().setStretchLastSection(True)
        self.results_table.horizontalHeader().setDefaultSectionSize(180)
        self.results_table.verticalHeader().setVisible(False)

        search_layout.addWidget(self.results_table)

        # Result info label (total count etc.)
        self.result_info_label = QLabel("Ready for new search.")
        search_layout.addWidget(self.result_info_label)

        # "Hack style" log console
        self.log_console = QPlainTextEdit()
        self.log_console.setReadOnly(True)
        self.log_console.setMaximumHeight(150)
        self.log_console.setPlaceholderText("Search log will appear here (hacker-style output)...")
        search_layout.addWidget(self.log_console)

        # Export buttons
        export_layout = QHBoxLayout()
        self.export_csv_button = QPushButton("Export results to CSV")
        self.export_csv_button.clicked.connect(self.export_to_csv)
        self.export_bibtex_button = QPushButton("Export results to BibTeX")
        self.export_bibtex_button.clicked.connect(self.export_to_bibtex)

        export_layout.addWidget(self.export_csv_button)
        export_layout.addWidget(self.export_bibtex_button)
        export_layout.addStretch()

        search_layout.addLayout(export_layout)

        # --- History Tab --- #
        history_tab = QWidget()
        history_layout = QVBoxLayout(history_tab)

        self.history_list = QListWidget()
        self.history_list.itemClicked.connect(self.on_history_item_clicked)

        history_layout.addWidget(QLabel("Previous searches:"))
        history_layout.addWidget(self.history_list)

        history_button_layout = QHBoxLayout()
        self.delete_history_button = QPushButton("Delete selected search")
        self.delete_history_button.clicked.connect(self.delete_selected_history)
        self.clear_history_button = QPushButton("Clear all history")
        self.clear_history_button.clicked.connect(self.clear_all_history)

        history_button_layout.addWidget(self.delete_history_button)
        history_button_layout.addWidget(self.clear_history_button)
        history_button_layout.addStretch()

        history_layout.addLayout(history_button_layout)

        # Add tabs to main widget
        tabs.addTab(search_tab, "Search")
        tabs.addTab(history_tab, "History")

    # ---------------------- Theme ---------------------- #

    def on_theme_toggled(self, state):
        self.dark_mode = state == Qt.Checked
        if self.dark_mode:
            self.apply_dark_theme()
        else:
            self.apply_light_theme()

    def apply_dark_theme(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #121212;
                color: #f0f0f0;
            }
            QWidget {
                background-color: #121212;
                color: #f0f0f0;
            }
            QLineEdit, QSpinBox, QTableWidget, QListWidget, QPlainTextEdit {
                background-color: #1e1e1e;
                color: #00ff7f;
                border: 1px solid #444;
            }
            QPushButton {
                background-color: #2e2e2e;
                color: #f0f0f0;
                border: 1px solid #555;
                padding: 4px 8px;
            }
            QPushButton:hover {
                background-color: #3a3a3a;
            }
            QHeaderView::section {
                background-color: #1e1e1e;
                color: #f0f0f0;
                border: 1px solid #444;
            }
        """)

    def apply_light_theme(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f5f5f5;
                color: #202020;
            }
            QWidget {
                background-color: #f5f5f5;
                color: #202020;
            }
            QLineEdit, QSpinBox, QTableWidget, QListWidget, QPlainTextEdit {
                background-color: #ffffff;
                color: #202020;
                border: 1px solid #cccccc;
            }
            QPushButton {
                background-color: #e0e0e0;
                color: #202020;
                border: 1px solid #b0b0b0;
                padding: 4px 8px;
            }
            QPushButton:hover {
                background-color: #d0d0d0;
            }
            QHeaderView::section {
                background-color: #e0e0e0;
                color: #202020;
                border: 1px solid #b0b0b0;
            }
        """)

    # ---------------------- New / Clear ---------------------- #

    def on_new_search_clicked(self):
        # agar abhi search chal rahi ho to clear mat karo
        if self.search_worker is not None and self.search_worker.isRunning():
            QMessageBox.information(self, "Search running", "Wait for the current search to finish.")
            return

        self.keyword_input.clear()
        self.year_from_input.setValue(2020)
        self.year_to_input.setValue(2025)
        self.max_results_input.setValue(200)

        self.current_results = []
        self.current_search_id = None
        self.populate_results_table([])

        self.result_info_label.setText("Ready for new search.")
        self.log_console.clear()
        self.log_console.appendPlainText(">> New search session started. Enter keywords and press Search.\n")

    # ---------------------- Search logic ---------------------- #

    def on_search_clicked(self):
        if self.search_worker is not None and self.search_worker.isRunning():
            QMessageBox.information(self, "Search running", "A search is already in progress.")
            return

        keywords = self.keyword_input.text().strip()
        year_from = self.year_from_input.value()
        year_to = self.year_to_input.value()
        max_results = self.max_results_input.value()

        if not keywords:
            QMessageBox.warning(self, "Input error", "Please enter some keywords.")
            return

        if year_from > year_to:
            QMessageBox.warning(self, "Input error", "From year cannot be greater than To year.")
            return

        self.search_button.setEnabled(False)
        self.search_button.setText("Searching...")
        self.result_info_label.setText("Searching...")
        self.log_console.clear()
        self.log_console.appendPlainText(">> Starting distributed search...\n")

        # Start worker thread
        self.search_worker = SearchWorker(keywords, year_from, year_to, max_results, self)
        self.search_worker.finished.connect(self.on_search_finished)
        self.search_worker.error.connect(self.on_search_error)
        self.search_worker.progress.connect(self.on_search_progress)
        self.search_worker.start()

    def on_search_progress(self, message: str):
        self.log_console.appendPlainText(message)

    def on_search_finished(self, results_obj, message: str):
        # called in GUI thread
        self.search_worker = None
        results: List[Paper] = results_obj

        self.search_button.setEnabled(True)
        self.search_button.setText("Search")

        if not results:
            self.result_info_label.setText("No results found.")
            QMessageBox.information(self, "No results", "No papers found for this query and year range.")
            self.current_results = []
            self.current_search_id = None
            self.populate_results_table([])
            return

        # Save search and results in DB
        keywords = self.keyword_input.text().strip()
        year_from = self.year_from_input.value()
        year_to = self.year_to_input.value()

        search_id = self.db.add_search(keywords, year_from, year_to)
        for p in results:
            pid = self.db.add_or_get_paper(
                title=p.title,
                authors=p.authors,
                year=p.year,
                abstract=p.abstract,
                source=p.source,
                url=p.url,
                pdf_url=p.pdf_url,
            )
            self.db.link_search_paper(search_id, pid)

        self.current_results = results
        self.current_search_id = search_id
        self.populate_results_table(results)
        self._load_history()  # refresh history tab

        self.result_info_label.setText(f"Total results: {len(results)}")
        self.log_console.appendPlainText("\n" + message)

    def on_search_error(self, error_message: str):
        self.search_worker = None
        self.search_button.setEnabled(True)
        self.search_button.setText("Search")
        self.result_info_label.setText("Error during search.")
        self.log_console.appendPlainText(f">> ERROR: {error_message}")
        QMessageBox.critical(self, "Search error", f"An error occurred:\n{error_message}")

    def populate_results_table(self, papers: List[Paper]):
        self.results_table.setRowCount(0)
        if not papers:
            return

        self.results_table.setRowCount(len(papers))

        for row, p in enumerate(papers):
            self.results_table.setItem(row, 0, QTableWidgetItem(p.title))
            self.results_table.setItem(row, 1, QTableWidgetItem(p.authors))
            self.results_table.setItem(row, 2, QTableWidgetItem(str(p.year)))
            self.results_table.setItem(row, 3, QTableWidgetItem(p.source))
            short_abs = (p.abstract[:300] + "...") if len(p.abstract) > 300 else p.abstract
            self.results_table.setItem(row, 4, QTableWidgetItem(short_abs))
            self.results_table.setItem(row, 5, QTableWidgetItem(p.url))
            self.results_table.setItem(row, 6, QTableWidgetItem(p.pdf_url))

        self.results_table.resizeColumnsToContents()

    def on_result_double_clicked(self, row: int, col: int):
        """
        Double-click on Page Link or PDF Link opens in browser.
        """
        if col not in (5, 6):
            return

        url_item = self.results_table.item(row, col)
        if not url_item:
            return

        url = url_item.text().strip()
        if not url:
            QMessageBox.information(self, "No URL", "No URL available for this entry.")
            return

        webbrowser.open(url)

    # ---------------------- History ---------------------- #

    def _load_history(self):
        self.history_list.clear()
        searches = self.db.get_all_searches()
        for s in searches:
            text = f"{s['keywords']} ({s['year_from']}-{s['year_to']})  [{s['created_at']}]"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, s["id"])
            self.history_list.addItem(item)

    def on_history_item_clicked(self, item: QListWidgetItem):
        search_id = item.data(Qt.UserRole)
        papers_data: List[Dict] = self.db.get_papers_for_search(search_id)

        papers = []
        for d in papers_data:
            p = Paper(
                title=d.get("title", ""),
                authors=d.get("authors", ""),
                year=d.get("year", 0),
                abstract=d.get("abstract", ""),
                source=d.get("source", ""),
                url=d.get("url", ""),
                pdf_url=d.get("pdf_url", ""),
            )
            papers.append(p)

        self.current_results = papers
        self.current_search_id = search_id
        self.populate_results_table(papers)
        self.result_info_label.setText(f"Total results (from history): {len(papers)}")
        self.log_console.clear()
        self.log_console.appendPlainText(f">> Loaded results from history search #{search_id}")

    def delete_selected_history(self):
        item = self.history_list.currentItem()
        if not item:
            QMessageBox.information(self, "No selection", "Please select a history entry to delete.")
            return

        search_id = item.data(Qt.UserRole)
        reply = QMessageBox.question(
            self,
            "Confirm delete",
            "Delete this search and its mapping to results?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.db.delete_search(search_id)
            self._load_history()

    def clear_all_history(self):
        reply = QMessageBox.question(
            self,
            "Confirm clear",
            "Clear ALL search history? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.db.clear_history()
            self._load_history()
            self.current_results = []
            self.current_search_id = None
            self.populate_results_table([])
            self.result_info_label.setText("History cleared. Ready for new search.")
            self.log_console.clear()

    # ---------------------- Export ---------------------- #

    def export_to_csv(self):
        if not self.current_results:
            QMessageBox.information(self, "No data", "No results to export.")
            return

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save CSV",
            "results.csv",
            "CSV Files (*.csv)",
        )
        if not path:
            return

        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(["Title", "Authors", "Year", "Source", "Abstract", "Page Link", "PDF Link"])
                for p in self.current_results:
                    writer.writerow([p.title, p.authors, p.year, p.source, p.abstract, p.url, p.pdf_url])
            QMessageBox.information(self, "Export complete", "Results exported to CSV successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Export error", f"Failed to export CSV:\n{e}")

    def export_to_bibtex(self):
        if not self.current_results:
            QMessageBox.information(self, "No data", "No results to export.")
            return

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save BibTeX",
            "results.bib",
            "BibTeX Files (*.bib)",
        )
        if not path:
            return

        try:
            with open(path, "w", encoding="utf-8") as f:
                for i, p in enumerate(self.current_results, start=1):
                    key = f"{p.authors.split(',')[0].replace(' ', '') if p.authors else 'paper'}{p.year}_{i}"
                    entry_type = "article" if p.source in ("arXiv", "PubMed") else "misc"
                    f.write(f"@{entry_type}{{{key},\n")
                    f.write(f"  title = {{{p.title}}},\n")
                    if p.authors:
                        f.write(f"  author = {{{p.authors}}},\n")
                    if p.year:
                        f.write(f"  year = {{{p.year}}},\n")
                    if p.source:
                        f.write(f"  journal = {{{p.source}}},\n")
                    if p.url:
                        f.write(f"  url = {{{p.url}}},\n")
                    f.write("}\n\n")
            QMessageBox.information(self, "Export complete", "Results exported to BibTeX successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Export error", f"Failed to export BibTeX:\n{e}")

    # ---------------------- Close ---------------------- #

    def closeEvent(self, event):
        self.db.close()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = ResearchPaperApp()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
